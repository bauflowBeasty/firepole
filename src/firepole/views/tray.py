"""Icon next to the clock and its menu."""

from typing import Protocol

from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QSystemTrayIcon, QWidget
from qfluentwidgets import Action, FluentIcon, SystemTrayMenu


class TrayActions(Protocol):
    """Tray actions; implemented by the shell presenter."""

    def tray_open_requested(self) -> None:
        """Show the window."""
        ...

    def tray_toggle_pause_requested(self) -> None:
        """Pause or resume everything."""
        ...

    def tray_menu_opened(self) -> None:
        """Refresh labels before the menu shows."""
        ...

    def quit_requested(self) -> None:
        """Quit the app."""
        ...


class Tray(QSystemTrayIcon):
    """Tray icon with Open, Pause all or Resume all, and Quit."""

    def __init__(self, icon: QIcon, parent: QWidget) -> None:
        """Create the icon.

        Args:
            icon: Icon shown next to the clock.
            parent: Window that owns the icon.
        """
        super().__init__(icon, parent)
        self.setToolTip("Firepole")
        self.menu = SystemTrayMenu(parent=parent)
        self.open_action = Action(FluentIcon.HOME, self.tr("Open Firepole"), self.menu)
        self.pause_action = Action(FluentIcon.PAUSE, self.tr("Pause all"), self.menu)
        self.quit_action = QAction(self.tr("Quit"), self.menu)
        self.menu.addActions([self.open_action, self.pause_action])
        self.menu.addSeparator()
        self.menu.addAction(self.quit_action)
        self.setContextMenu(self.menu)

    def set_actions(self, actions: TrayActions) -> None:
        """Forward menu choices and double clicks to ``actions``.

        Args:
            actions: Receiver of tray actions.
        """
        self.open_action.triggered.connect(actions.tray_open_requested)
        self.pause_action.triggered.connect(actions.tray_toggle_pause_requested)
        self.quit_action.triggered.connect(actions.quit_requested)
        self.menu.aboutToShow.connect(actions.tray_menu_opened)
        self._open = actions.tray_open_requested
        self.activated.connect(self._activated)

    def _activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        clicks = (
            QSystemTrayIcon.ActivationReason.DoubleClick,
            QSystemTrayIcon.ActivationReason.Trigger,
        )
        if reason in clicks:
            self._open()

    def set_paused(self, all_paused: bool) -> None:
        """Label the pause entry as pause or resume.

        Args:
            all_paused: Whether the queue is paused.
        """
        if all_paused:
            self.pause_action.setText(self.tr("Resume all"))
            self.pause_action.setIcon(FluentIcon.PLAY.icon())
        else:
            self.pause_action.setText(self.tr("Pause all"))
            self.pause_action.setIcon(FluentIcon.PAUSE.icon())
