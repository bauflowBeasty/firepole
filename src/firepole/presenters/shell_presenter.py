"""Behaviour of the main window, the tray icon and closing the app."""

from enum import StrEnum
from typing import Protocol

from firepole.domain.models import CloseAction
from firepole.services.settings_store import SettingsStore


class TrayNotice(StrEnum):
    """Notifications shown from the tray icon."""

    STILL_RUNNING = "still_running"
    DOWNLOAD_FINISHED = "download_finished"


class ShellView(Protocol):
    """Window, tray icon and application lifetime."""

    def show_window(self) -> None:
        """Show and focus the main window."""
        ...

    def hide_window(self) -> None:
        """Hide the main window, keeping the tray icon."""
        ...

    def is_window_visible(self) -> bool:
        """Whether the main window is on screen."""
        ...

    def ask_close_action(self) -> tuple[CloseAction, bool] | None:
        """Ask what closing the window should do: the choice and whether to remember it."""
        ...

    def show_tray_notice(self, notice: TrayNotice, detail: str = "") -> None:
        """Show a Windows notification from the tray icon."""
        ...

    def set_tray_paused(self, all_paused: bool) -> None:
        """Label the tray's pause entry as pause or resume."""
        ...

    def quit_application(self) -> None:
        """End the process."""
        ...

    def restart_application(self) -> None:
        """Start a new instance and end this one."""
        ...


class QueueControl(Protocol):
    """The part of the queue the shell needs."""

    def shutdown(self) -> None:
        """Stop downloads and store the queue."""
        ...

    def pause_all(self) -> None:
        """Pause everything."""
        ...

    def resume_all(self) -> None:
        """Resume everything."""
        ...

    def all_paused(self) -> bool:
        """Whether the queue is paused."""
        ...


class ShellPresenter:
    """Decides what the close button, the tray icon and a second launch do."""

    def __init__(self, view: ShellView, settings: SettingsStore, queue: QueueControl) -> None:
        """Create the presenter.

        Args:
            view: Window and tray.
            settings: User settings.
            queue: Queue controls.
        """
        self._view = view
        self._settings = settings
        self._queue = queue

    def start(self, minimized: bool) -> None:
        """Show the window unless the app was started minimized.

        Args:
            minimized: Whether to start hidden in the tray.
        """
        if not minimized:
            self._view.show_window()

    def close_requested(self) -> None:
        """Handle the window's close button according to the user's preference."""
        action = self._settings.get().close_action
        if action is CloseAction.ASK:
            answer = self._view.ask_close_action()
            if answer is None:
                return
            action, remember = answer
            if remember:
                self._settings.update(close_action=action)
        if action is CloseAction.QUIT:
            self.quit_requested()
        else:
            self._hide_to_tray()

    def tray_open_requested(self) -> None:
        """Show the window from the tray."""
        self._view.show_window()

    def second_instance_started(self) -> None:
        """Show the window when the user launches the app again."""
        self._view.show_window()

    def tray_menu_opened(self) -> None:
        """Refresh the tray menu labels before it appears."""
        self._view.set_tray_paused(self._queue.all_paused())

    def tray_toggle_pause_requested(self) -> None:
        """Pause or resume the whole queue from the tray."""
        if self._queue.all_paused():
            self._queue.resume_all()
        else:
            self._queue.pause_all()
        self._view.set_tray_paused(self._queue.all_paused())

    def quit_requested(self) -> None:
        """Stop downloads, store the queue and end the process."""
        self._queue.shutdown()
        self._view.quit_application()

    def restart_requested(self) -> None:
        """Stop downloads, store the queue and start a fresh instance."""
        self._queue.shutdown()
        self._view.restart_application()

    def download_finished(self, title: str) -> None:
        """Announce a finished download when the window is hidden.

        Args:
            title: Title of the finished video.
        """
        if not self._view.is_window_visible():
            self._view.show_tray_notice(TrayNotice.DOWNLOAD_FINISHED, title)

    def _hide_to_tray(self) -> None:
        self._view.hide_window()
        if not self._settings.get().tray_notice_shown:
            self._view.show_tray_notice(TrayNotice.STILL_RUNNING)
            self._settings.update(tray_notice_shown=True)
