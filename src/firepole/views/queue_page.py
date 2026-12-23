"""Queue, Scheduled and Finished pages, and the view that drives all three."""

from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path
from typing import Protocol

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget
from qfluentwidgets import (
    BodyLabel,
    FluentIcon,
    InfoBar,
    InfoBarPosition,
    PushButton,
    SmoothScrollArea,
    TitleLabel,
)

from firepole.domain.models import DownloadItem, DownloadStatus, Quality
from firepole.presenters.messages import MessageKey, MessageKind
from firepole.views import texts, theme
from firepole.views.add_bar import AddBar
from firepole.views.download_row import DownloadRow
from firepole.views.queue_footer import QueueFooter
from firepole.views.thumbnails import ThumbnailLoader

INFO_MS = 3000
ERROR_MS = 6000


class QueueActions(Protocol):
    """User actions the queue pages forward; implemented by the queue presenter."""

    def add(
        self, url: str, quality: Quality | None, folder: Path | None, scheduled_at: datetime | None
    ) -> None:
        """Add a link."""
        ...

    def pause(self, item_id: str) -> None:
        """Pause an item."""
        ...

    def resume(self, item_id: str) -> None:
        """Resume an item."""
        ...

    def remove(self, item_id: str) -> None:
        """Remove an item."""
        ...

    def start_now(self, item_id: str) -> None:
        """Start a scheduled item now."""
        ...

    def reveal(self, item_id: str) -> None:
        """Show an item's file."""
        ...

    def pause_all(self) -> None:
        """Pause everything."""
        ...

    def resume_all(self) -> None:
        """Resume everything."""
        ...

    def set_parallel(self, enabled: bool, max_parallel: int) -> None:
        """Change parallel downloads."""
        ...

    def set_speed_limit(self, kbps: int | None) -> None:
        """Change the speed limit."""
        ...

    def clear_finished(self) -> None:
        """Remove finished items from the list."""
        ...


class QueuePage(QWidget):
    """A titled, filtered list of downloads with optional controls."""

    def __init__(
        self,
        object_name: str,
        title: str,
        empty_text: str,
        accepts: Callable[[DownloadItem], bool],
        thumbnails: ThumbnailLoader,
        with_controls: bool = False,
        with_clear: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        """Create the page.

        Args:
            object_name: Unique name required by the navigation.
            title: Page heading.
            empty_text: Text shown when the list is empty.
            accepts: Which items this page lists.
            thumbnails: Shared thumbnail loader.
            with_controls: Show the link bar and the footer.
            with_clear: Show the "Clear list" button.
            parent: Parent widget.
        """
        super().__init__(parent)
        self.setObjectName(object_name)
        self.accepts = accepts
        self._thumbnails = thumbnails
        self._rows: dict[str, DownloadRow] = {}
        self._actions: QueueActions | None = None

        self.title_label = TitleLabel(title, self)
        self.add_bar: AddBar | None = AddBar(self) if with_controls else None
        self.footer: QueueFooter | None = QueueFooter(self) if with_controls else None
        self.clear_button: PushButton | None = None

        header = QHBoxLayout()
        header.addWidget(self.title_label)
        header.addStretch(1)
        if with_clear:
            self.clear_button = PushButton(FluentIcon.BROOM, self.tr("Clear list"), self)
            self.clear_button.setToolTip(self.tr("Removes them from the list. Files stay on disk."))
            header.addWidget(self.clear_button)

        self.surface = QFrame(self)
        self.surface.setObjectName("listSurface")
        self.surface.setStyleSheet(
            f"#listSurface {{ background: {theme.SURFACE_COLOR};"
            f" border: 1px solid {theme.DIVIDER_COLOR}; border-radius: 7px; }}"
        )
        self.list_layout = QVBoxLayout(self.surface)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(0)

        self.empty_label = BodyLabel(empty_text, self)
        self.empty_label.setTextColor(theme.MUTED_TEXT_COLOR, theme.MUTED_TEXT_COLOR)
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setWordWrap(True)

        content = QWidget()
        content.setObjectName("scrollContent")
        content.setStyleSheet("#scrollContent { background: transparent; }")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.addWidget(self.surface)
        content_layout.addWidget(self.empty_label)
        content_layout.addStretch(1)
        scroll = SmoothScrollArea(self)
        scroll.setWidget(content)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("SmoothScrollArea { background: transparent; border: none; }")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 16)
        layout.setSpacing(16)
        layout.addLayout(header)
        if self.add_bar is not None:
            layout.addWidget(self.add_bar)
            QShortcut(QKeySequence.StandardKey.Paste, self, self._paste_anywhere)
        layout.addWidget(scroll, 1)
        if self.footer is not None:
            layout.addWidget(self.footer)
        self._refresh_empty()

    def set_actions(self, actions: QueueActions) -> None:
        """Forward this page's user actions to ``actions``.

        Args:
            actions: Receiver of user actions.
        """
        self._actions = actions
        if self.add_bar is not None:
            self.add_bar.add_requested.connect(actions.add)
        if self.footer is not None:
            self.footer.parallel_changed.connect(actions.set_parallel)
            self.footer.speed_limit_changed.connect(actions.set_speed_limit)
            self.footer.pause_all_clicked.connect(actions.pause_all)
            self.footer.resume_all_clicked.connect(actions.resume_all)
        if self.clear_button is not None:
            self.clear_button.clicked.connect(actions.clear_finished)

    def row(self, item_id: str) -> DownloadRow | None:
        """Return the row showing an item, if listed here."""
        return self._rows.get(item_id)

    def item_ids(self) -> list[str]:
        """Return the listed item ids in display order."""
        ids = []
        for index in range(self.list_layout.count()):
            layout_item = self.list_layout.itemAt(index)
            widget = layout_item.widget() if layout_item else None
            if isinstance(widget, DownloadRow):
                ids.append(widget.item_id)
        return ids

    def show_items(self, items: Sequence[DownloadItem]) -> None:
        """Replace the list with the accepted items, in queue order.

        Args:
            items: Every item in the queue.
        """
        for item_id in list(self._rows):
            self._drop(item_id)
        for item in sorted(items, key=self._sort_key):
            if self.accepts(item):
                self._insert(item, animate=False)
        self._refresh_empty()

    def show_item(self, item: DownloadItem) -> None:
        """Add, update or drop one item depending on whether this page accepts it.

        Args:
            item: Item that changed.
        """
        row = self._rows.get(item.id)
        if not self.accepts(item):
            if row is not None:
                self._drop(item.id)
                self._refresh_empty()
            return
        if row is None:
            self._insert(item, animate=True)
            self._refresh_empty()
        else:
            row.update_item(item)

    def drop_item(self, item_id: str) -> None:
        """Remove an item's row if present.

        Args:
            item_id: Item to drop.
        """
        if item_id in self._rows:
            self._drop(item_id)
            self._refresh_empty()

    @staticmethod
    def _sort_key(item: DownloadItem) -> tuple[int, float]:
        if item.status is DownloadStatus.DONE:
            return (1, item.created_at.timestamp())
        return (0, float(item.order))

    def _insert(self, item: DownloadItem, animate: bool) -> None:
        row = DownloadRow(item, self._thumbnails, self.surface)
        if self._actions is not None:
            row.pause_clicked.connect(self._actions.pause)
            row.resume_clicked.connect(self._actions.resume)
            row.remove_clicked.connect(self._actions.remove)
            row.start_now_clicked.connect(self._actions.start_now)
            row.reveal_clicked.connect(self._actions.reveal)
        self._rows[item.id] = row
        self.list_layout.addWidget(row)
        if animate:
            row.grow_in()

    def _drop(self, item_id: str) -> None:
        row = self._rows.pop(item_id)
        self.list_layout.removeWidget(row)
        row.deleteLater()

    def _refresh_empty(self) -> None:
        has_rows = bool(self._rows)
        self.surface.setVisible(has_rows)
        self.empty_label.setVisible(not has_rows)

    def _paste_anywhere(self) -> None:
        if self.add_bar is not None:
            self.add_bar.focus_and_paste()


class QueueViewGroup:
    """Presents the three queue pages to the presenter as a single view."""

    def __init__(self, pages: Sequence[QueuePage], message_parent: QWidget) -> None:
        """Create the group.

        Args:
            pages: Pages to drive; the first one owns the link bar and footer.
            message_parent: Widget that hosts notifications.
        """
        self.pages = list(pages)
        self._message_parent = message_parent
        self._items: dict[str, DownloadItem] = {}

    def set_actions(self, actions: QueueActions) -> None:
        """Forward user actions from every page.

        Args:
            actions: Receiver of user actions.
        """
        for page in self.pages:
            page.set_actions(actions)

    def render_items(self, items: Sequence[DownloadItem]) -> None:
        """Show the whole queue on every page."""
        self._items = {i.id: i for i in items}
        for page in self.pages:
            page.show_items(items)
        self._refresh_summary()

    def update_item(self, item: DownloadItem) -> None:
        """Show the new state of one item on every page."""
        self._items[item.id] = item
        for page in self.pages:
            page.show_item(item)
        self._refresh_summary()

    def remove_item(self, item_id: str) -> None:
        """Stop showing an item on every page."""
        self._items.pop(item_id, None)
        for page in self.pages:
            page.drop_item(item_id)
        self._refresh_summary()

    def set_footer(
        self,
        parallel_enabled: bool,
        max_parallel: int,
        speed_limit_kbps: int | None,
        all_paused: bool,
    ) -> None:
        """Show the queue-wide controls."""
        for page in self.pages:
            if page.footer is not None:
                page.footer.set_state(parallel_enabled, max_parallel, speed_limit_kbps, all_paused)

    def set_defaults(self, folder: Path, quality: Quality) -> None:
        """Show the default folder and quality for new links."""
        for page in self.pages:
            if page.add_bar is not None:
                page.add_bar.set_defaults(folder, quality)

    def clear_url_input(self) -> None:
        """Reset the link bar after a link was added."""
        for page in self.pages:
            if page.add_bar is not None:
                page.add_bar.reset()

    def show_message(self, kind: MessageKind, key: MessageKey, detail: str = "") -> None:
        """Show a short notification in the top right corner."""
        show = {
            MessageKind.INFO: InfoBar.info,
            MessageKind.SUCCESS: InfoBar.success,
            MessageKind.WARNING: InfoBar.warning,
            MessageKind.ERROR: InfoBar.error,
        }[kind]
        show(
            title="",
            content=texts.message_text(key, detail),
            duration=ERROR_MS if kind is MessageKind.ERROR else INFO_MS,
            position=InfoBarPosition.TOP_RIGHT,
            parent=self._message_parent,
        )

    def _refresh_summary(self) -> None:
        summary = texts.summary_label(list(self._items.values()))
        for page in self.pages:
            if page.footer is not None:
                page.footer.set_summary(summary)


def create_queue_pages(message_parent: QWidget) -> tuple[QueueViewGroup, list[QueuePage]]:
    """Build the Queue, Scheduled and Finished pages and the view that drives them.

    Args:
        message_parent: Widget that hosts notifications, usually the main window.

    Returns:
        The view for the presenter and the pages, in navigation order.
    """
    thumbnails = ThumbnailLoader()
    tr = message_parent.tr
    pages = [
        QueuePage(
            "queuePage",
            tr("Queue"),
            tr("Paste a link above to start a download."),
            lambda i: i.status is not DownloadStatus.DONE,
            thumbnails,
            with_controls=True,
        ),
        QueuePage(
            "scheduledPage",
            tr("Scheduled"),
            tr("No scheduled downloads. Use the clock button next to the link to schedule one."),
            lambda i: i.status is DownloadStatus.SCHEDULED,
            thumbnails,
        ),
        QueuePage(
            "finishedPage",
            tr("Finished"),
            tr("Finished downloads will appear here."),
            lambda i: i.status is DownloadStatus.DONE,
            thumbnails,
            with_clear=True,
        ),
    ]
    return QueueViewGroup(pages, message_parent), pages
