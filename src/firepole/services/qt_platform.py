"""Clock, timer and Explorer integration."""

import subprocess
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QDesktopServices


class QtClock:
    """Local time from the operating system."""

    def now(self) -> datetime:
        """Return the current local time, timezone-aware."""
        return datetime.now().astimezone()


class QtTicker:
    """Repeating timer on the Qt event loop."""

    def __init__(self) -> None:
        """Create the timer."""
        self._timer = QTimer()

    def start(self, interval_ms: int, callback: Callable[[], None]) -> None:
        """Call ``callback`` every ``interval_ms`` milliseconds.

        Args:
            interval_ms: Interval in milliseconds.
            callback: Function to call.
        """
        self._timer.timeout.connect(callback)
        self._timer.start(interval_ms)


def explorer_select_command(path: Path) -> str:
    """Build the command line that opens Explorer with a file selected.

    Explorer only understands ``/select,"<path>"`` with the quotes around the path alone, so the
    command is built as a string instead of letting ``subprocess`` quote the whole argument.

    Args:
        path: File to select.

    Returns:
        The command line.
    """
    return f'explorer /select,"{path}"'


class ExplorerRevealer:
    """Shows files in Windows Explorer."""

    def reveal(self, path: Path) -> None:
        """Select a file in Explorer, or open the nearest existing folder.

        Args:
            path: File or folder to show.
        """
        if path.is_file():
            subprocess.Popen(explorer_select_command(path))
            return
        folder = path if path.is_dir() else path.parent
        while not folder.exists() and folder != folder.parent:
            folder = folder.parent
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
