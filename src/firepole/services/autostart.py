"""Starting the app when the user signs in to Windows."""

import winreg
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "Firepole"


class WindowsAutostart:
    """Registers the packaged executable in the current user's ``Run`` key."""

    def __init__(self, exe: Path | None, key_path: str = RUN_KEY) -> None:
        """Create the service.

        Args:
            exe: Packaged executable, or ``None`` when running from source.
            key_path: Registry key under ``HKEY_CURRENT_USER``; changed only by tests.
        """
        self._exe = exe
        self._key_path = key_path

    def is_supported(self) -> bool:
        """Whether autostart can be configured, which needs a packaged executable."""
        return self._exe is not None

    def set_enabled(self, enabled: bool) -> None:
        """Add or remove the registry entry.

        Args:
            enabled: Whether Firepole should start, minimized, when Windows starts.

        Raises:
            OSError: The registry could not be changed.
        """
        if self._exe is None:
            return
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, self._key_path) as key:
            if enabled:
                winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, f'"{self._exe}" --minimized')
            else:
                try:
                    winreg.DeleteValue(key, VALUE_NAME)
                except FileNotFoundError:
                    pass
