"""Behaviour of the settings screen."""

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Protocol

from firepole.domain.models import CloseAction, Quality, Settings
from firepole.services.ports import Autostart, ToolUpdater, UpdateResult
from firepole.services.settings_store import SettingsStore


class SettingsView(Protocol):
    """What the settings screen can display."""

    def show_settings(
        self,
        settings: Settings,
        languages: Sequence[str],
        autostart_supported: bool,
        ytdlp_version: str | None,
    ) -> None:
        """Show every setting."""
        ...

    def show_update_running(self) -> None:
        """Show that the download engine is updating."""
        ...

    def show_update_result(self, result: UpdateResult) -> None:
        """Show how the update ended."""
        ...

    def ask_restart_for_language(self) -> bool:
        """Ask whether to restart now to apply a new language."""
        ...


class SettingsPresenter:
    """Applies changes made on the settings screen."""

    def __init__(
        self,
        view: SettingsView,
        settings: SettingsStore,
        updater: ToolUpdater,
        autostart: Autostart,
        languages: Sequence[str],
        ytdlp_version: Callable[[], str | None],
        restart: Callable[[], None],
    ) -> None:
        """Create the presenter.

        Args:
            view: Settings screen.
            settings: User settings.
            updater: Updates yt-dlp.
            autostart: Starts the app with Windows.
            languages: Available language codes.
            ytdlp_version: Returns the version of yt-dlp in use.
            restart: Restarts the app.
        """
        self._view = view
        self._settings = settings
        self._updater = updater
        self._autostart = autostart
        self._languages = list(languages)
        self._ytdlp_version = ytdlp_version
        self._restart = restart

    def start(self) -> None:
        """Show the current settings."""
        self._render()

    def set_download_dir(self, folder: Path) -> None:
        """Change the default download folder.

        Args:
            folder: New folder.
        """
        self._settings.update(download_dir=folder)

    def set_default_quality(self, quality: Quality) -> None:
        """Change the default quality.

        Args:
            quality: New quality.
        """
        self._settings.update(default_quality=quality)

    def set_close_completely(self, enabled: bool) -> None:
        """Choose whether the close button quits or hides to the tray.

        Args:
            enabled: True to quit, False to hide.
        """
        self._settings.update(close_action=CloseAction.QUIT if enabled else CloseAction.TRAY)

    def set_language(self, code: str) -> None:
        """Change the interface language, offering to restart.

        Args:
            code: Language code such as ``en`` or ``es``.
        """
        if code == self._settings.get().language:
            return
        self._settings.update(language=code)
        if self._view.ask_restart_for_language():
            self._restart()

    def set_start_with_windows(self, enabled: bool) -> None:
        """Turn autostart on or off, keeping the old value if Windows refuses.

        Args:
            enabled: Whether to start with Windows.
        """
        try:
            self._autostart.set_enabled(enabled)
        except OSError:
            self._render()
            return
        self._settings.update(start_with_windows=enabled)

    def update_ytdlp(self) -> None:
        """Update the download engine."""
        self._view.show_update_running()
        self._updater.update(self._update_done)

    def _update_done(self, result: UpdateResult) -> None:
        self._view.show_update_result(result)
        if result.success:
            self._render()

    def _render(self) -> None:
        self._view.show_settings(
            self._settings.get(),
            self._languages,
            self._autostart.is_supported(),
            self._ytdlp_version(),
        )
