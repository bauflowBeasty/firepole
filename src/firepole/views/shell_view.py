"""Window, tray and process lifetime as seen by the shell presenter."""

import sys
from collections.abc import Callable

from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from firepole.domain.models import CloseAction
from firepole.presenters.shell_presenter import TrayNotice
from firepole.views.close_dialog import CloseDialog
from firepole.views.main_window import MainWindow
from firepole.views.texts import tray_notice_text
from firepole.views.tray import Tray

NOTICE_MS = 5000


class QtShellView:
    """Implements the shell view with the main window, the close dialog and the tray icon."""

    def __init__(self, window: MainWindow, tray: Tray, before_exit: Callable[[], None]) -> None:
        """Create the view.

        Args:
            window: Main window.
            tray: Tray icon.
            before_exit: Called right before the process ends or restarts, to release
                resources such as the single-instance guard.
        """
        self._window = window
        self._tray = tray
        self._before_exit = before_exit
        tray.show()

    def show_window(self) -> None:
        """Show, restore and focus the main window."""
        self._window.show()
        if self._window.isMinimized():
            self._window.showNormal()
        self._window.raise_()
        self._window.activateWindow()

    def hide_window(self) -> None:
        """Hide the main window, keeping the tray icon."""
        self._window.hide()

    def is_window_visible(self) -> bool:
        """Whether the main window is on screen and not minimized."""
        return self._window.isVisible() and not self._window.isMinimized()

    def ask_close_action(self) -> tuple[CloseAction, bool] | None:
        """Ask what closing the window should do."""
        return CloseDialog.ask(self._window)

    def show_tray_notice(self, notice: TrayNotice, detail: str = "") -> None:
        """Show a Windows notification from the tray icon."""
        title, body = tray_notice_text(notice, detail)
        self._tray.showMessage(title, body, QSystemTrayIcon.MessageIcon.Information, NOTICE_MS)

    def set_tray_paused(self, all_paused: bool) -> None:
        """Label the tray's pause entry."""
        self._tray.set_paused(all_paused)

    def quit_application(self) -> None:
        """Close everything and end the process."""
        self._before_exit()
        self._tray.hide()
        self._window.allow_close()
        self._window.close()
        QApplication.quit()

    def restart_application(self) -> None:
        """Start a fresh instance and end this one."""
        self._before_exit()
        args = [a for a in sys.argv[1:] if a != "--minimized"]
        if not getattr(sys, "frozen", False):
            args = ["-m", "firepole", *args]
        QProcess.startDetached(sys.executable, args)
        self._tray.hide()
        self._window.allow_close()
        self._window.close()
        QApplication.quit()
