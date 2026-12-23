"""The main window with its navigation."""

from PySide6.QtCore import QSize, Signal
from PySide6.QtGui import QCloseEvent, QIcon
from PySide6.QtWidgets import QWidget
from qfluentwidgets import FluentIcon, FluentWindow, NavigationItemPosition

from firepole.views.queue_page import QueuePage

MIN_WIDTH = 880
MIN_HEIGHT = 600


class MainWindow(FluentWindow):
    """Hosts the queue pages and the settings page in a Windows 11 style frame."""

    close_requested = Signal()

    def __init__(self, icon: QIcon, parent: QWidget | None = None) -> None:
        """Create the window.

        Args:
            icon: Window and taskbar icon.
            parent: Parent widget.
        """
        super().__init__(parent)
        self._closing = False
        self.setWindowTitle("Firepole")
        self.setWindowIcon(icon)
        self.setMinimumSize(QSize(MIN_WIDTH, MIN_HEIGHT))
        self.resize(1000, 680)
        self.navigationInterface.setExpandWidth(200)
        self.navigationInterface.setMinimumExpandWidth(MIN_WIDTH)
        self.navigationInterface.setReturnButtonVisible(False)

    def add_pages(self, queue_pages: list[QueuePage], settings_page: QWidget) -> None:
        """Place the pages in the navigation.

        Args:
            queue_pages: Queue, Scheduled and Finished pages.
            settings_page: Settings page.
        """
        queue, scheduled, finished = queue_pages
        self.addSubInterface(queue, FluentIcon.DOWNLOAD, self.tr("Queue"))
        self.addSubInterface(scheduled, FluentIcon.HISTORY, self.tr("Scheduled"))
        self.addSubInterface(finished, FluentIcon.ACCEPT, self.tr("Finished"))
        self.addSubInterface(
            settings_page, FluentIcon.SETTING, self.tr("Settings"), NavigationItemPosition.BOTTOM
        )
        self.navigationInterface.expand(useAni=False)

    def allow_close(self) -> None:
        """Let the next close event really close the window."""
        self._closing = True

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        """Ask the presenter what closing means instead of closing right away."""
        if self._closing:
            super().closeEvent(event)
            return
        event.ignore()
        self.close_requested.emit()
