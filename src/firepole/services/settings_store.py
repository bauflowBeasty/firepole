"""Single source of truth for the user's settings."""

import dataclasses
from pathlib import Path
from typing import Any, Protocol

from firepole.domain.models import Settings
from firepole.domain.serialization import settings_from_dict, settings_to_dict
from firepole.services.repositories import JsonFile


class SettingsListener(Protocol):
    """Receives settings after every change."""

    def settings_changed(self, settings: Settings) -> None:
        """Handle new settings."""
        ...


class SettingsStore:
    """Holds the current settings, saves every change and notifies listeners."""

    def __init__(self, file: JsonFile, default_download_dir: Path) -> None:
        """Load the settings.

        Args:
            file: Document holding the settings.
            default_download_dir: Folder used when none is stored.
        """
        self._file = file
        data = file.read()
        self._settings = settings_from_dict(
            data if isinstance(data, dict) else {}, default_download_dir
        )
        self._listeners: list[SettingsListener] = []

    def get(self) -> Settings:
        """Return the current settings."""
        return self._settings

    def update(self, **changes: Any) -> Settings:
        """Change some fields, save and notify listeners.

        Args:
            **changes: Field names of :class:`Settings` and their new values.

        Returns:
            The new settings.

        Raises:
            ValueError: A field name is not part of the settings.
        """
        known = {f.name for f in dataclasses.fields(Settings)}
        unknown = set(changes) - known
        if unknown:
            raise ValueError(f"Unknown settings: {', '.join(sorted(unknown))}")
        self._settings = dataclasses.replace(self._settings, **changes)
        self._file.write(settings_to_dict(self._settings))
        for listener in list(self._listeners):
            listener.settings_changed(self._settings)
        return self._settings

    def subscribe(self, listener: SettingsListener) -> None:
        """Notify a listener after every change.

        Args:
            listener: Object to notify.
        """
        self._listeners.append(listener)
