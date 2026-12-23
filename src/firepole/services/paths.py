"""Locations of the app's data, bundled tools and translations."""

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "Firepole"
YTDLP_EXE = "yt-dlp.exe"
DATA_DIR_ENV = "FIREPOLE_DATA_DIR"


def _version_key(version: str) -> tuple[int, ...]:
    try:
        return tuple(int(part) for part in version.split("."))
    except ValueError:
        return ()


@dataclass(frozen=True, slots=True)
class AppPaths:
    """Folders the app reads from and writes to.

    Attributes:
        app_root: Folder of the executable when packaged, repository root in development.
        data_dir: Per-user folder for settings, queue and updated tools.
    """

    app_root: Path
    data_dir: Path

    @property
    def bundled_tools_dir(self) -> Path:
        """Folder with the yt-dlp and ffmpeg shipped with the app."""
        return self.app_root / "tools"

    @property
    def user_tools_dir(self) -> Path:
        """Folder with the yt-dlp updated by the user."""
        return self.data_dir / "tools"

    @property
    def settings_file(self) -> Path:
        """Settings document."""
        return self.data_dir / "settings.json"

    @property
    def queue_file(self) -> Path:
        """Queue document."""
        return self.data_dir / "queue.json"

    def bundled_ytdlp_version(self) -> str | None:
        """Return the version of the bundled yt-dlp recorded at build time.

        Returns:
            The version string, or ``None`` when it was not recorded.
        """
        try:
            data = json.loads((self.bundled_tools_dir / "versions.json").read_text("utf-8"))
        except OSError, ValueError:
            return None
        version = data.get("yt-dlp") if isinstance(data, dict) else None
        return str(version) if version else None

    def ytdlp_exe(self, user_version: str | None) -> Path:
        """Choose which yt-dlp executable to run.

        The user's updated copy wins unless a newer app release bundles a newer one.

        Args:
            user_version: Version of the user's copy, as stored in the settings.

        Returns:
            Path of the executable to run.
        """
        user_copy = self.user_tools_dir / YTDLP_EXE
        bundled = self.bundled_tools_dir / YTDLP_EXE
        if not user_version or not user_copy.exists():
            return bundled
        bundled_version = self.bundled_ytdlp_version()
        if bundled_version and _version_key(bundled_version) > _version_key(user_version):
            return bundled
        return user_copy

    def translations_dir(self) -> Path:
        """Folder with the compiled translation files."""
        return Path(__file__).resolve().parents[1] / "i18n"


def default_app_paths() -> AppPaths:
    """Return the paths for this machine.

    ``FIREPOLE_DATA_DIR`` overrides the data folder, which tests use to stay isolated.

    Returns:
        Paths based on the executable location and ``%LOCALAPPDATA%``.
    """
    if getattr(sys, "frozen", False):
        app_root = Path(sys.executable).resolve().parent
    else:
        app_root = Path(__file__).resolve().parents[3]
    override = os.environ.get(DATA_DIR_ENV)
    if override:
        data_dir = Path(override)
    else:
        local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        data_dir = Path(local) / APP_NAME
    return AppPaths(app_root=app_root, data_dir=data_dir)


def default_download_dir() -> Path:
    """Return the ``Firepole`` folder inside the user's Videos folder.

    Returns:
        The default download folder (not created here).
    """
    from PySide6.QtCore import QStandardPaths

    videos = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MoviesLocation)
    return Path(videos or Path.home() / "Videos") / APP_NAME
