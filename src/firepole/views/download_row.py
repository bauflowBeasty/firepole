"""One row of the download list."""

from datetime import datetime

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, Qt, Signal, SignalInstance
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget
from qfluentwidgets import (
    BodyLabel,
    CaptionLabel,
    FluentIcon,
    IndeterminateProgressBar,
    ProgressBar,
    StrongBodyLabel,
    ToolTipFilter,
    TransparentPushButton,
    TransparentToolButton,
)

from firepole.domain.models import DownloadItem, DownloadStatus
from firepole.views import texts, theme
from firepole.views.thumbnails import ThumbnailLoader

THUMB_WIDTH = 80
THUMB_HEIGHT = 45
GROW_MS = 180


class Thumbnail(QWidget):
    """Rounded video preview with a neutral placeholder."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Create an empty preview.

        Args:
            parent: Parent widget.
        """
        super().__init__(parent)
        self.setFixedSize(THUMB_WIDTH, THUMB_HEIGHT)
        self._pixmap: QPixmap | None = None

    def set_pixmap(self, pixmap: QPixmap) -> None:
        """Show an image, cropped to fill the preview.

        Args:
            pixmap: Image to show.
        """
        self._pixmap = pixmap.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.update()

    def paintEvent(self, event: object) -> None:  # noqa: N802
        """Paint the image or the placeholder with rounded corners."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 4, 4)
        painter.setClipPath(path)
        if self._pixmap is None:
            painter.fillRect(self.rect(), QColor(theme.PLACEHOLDER_COLOR))
            return
        x = (self._pixmap.width() - self.width()) // 2
        y = (self._pixmap.height() - self.height()) // 2
        painter.drawPixmap(0, 0, self._pixmap, x, y, self.width(), self.height())


class DownloadRow(QWidget):
    """Shows one download and forwards its buttons as signals."""

    pause_clicked = Signal(str)
    resume_clicked = Signal(str)
    remove_clicked = Signal(str)
    start_now_clicked = Signal(str)
    reveal_clicked = Signal(str)

    def __init__(
        self, item: DownloadItem, thumbnails: ThumbnailLoader, parent: QWidget | None = None
    ) -> None:
        """Create the row.

        Args:
            item: Item to show.
            thumbnails: Shared thumbnail loader.
            parent: Parent widget.
        """
        super().__init__(parent)
        self.item_id = item.id
        self._thumbnails = thumbnails
        self._thumbnail_url: str | None = None

        self.thumbnail = Thumbnail(self)
        self.title_label = StrongBodyLabel(self)
        self.title_label.setMinimumWidth(120)
        self._meta_labels: list[CaptionLabel] = []
        self.meta_row = QHBoxLayout()
        self.meta_row.setSpacing(16)
        self.meta_row.addStretch(1)
        self.progress_bar = ProgressBar(self)
        self.progress_bar.setFixedHeight(3)
        self.busy_bar = IndeterminateProgressBar(self)
        self.busy_bar.setFixedHeight(3)
        self.percent_label = BodyLabel(self)
        self.percent_label.setFixedWidth(48)
        self.percent_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.pause_button = self._tool_button(
            FluentIcon.PAUSE, self.tr("Pause"), self.pause_clicked
        )
        self.resume_button = self._tool_button(
            FluentIcon.PLAY, self.tr("Resume"), self.resume_clicked
        )
        self.start_now_button = TransparentPushButton(self.tr("Start now"), self)
        self.start_now_button.clicked.connect(lambda: self.start_now_clicked.emit(self.item_id))
        self.reveal_button = TransparentPushButton(
            FluentIcon.FOLDER, self.tr("Show in folder"), self
        )
        self.reveal_button.clicked.connect(lambda: self.reveal_clicked.emit(self.item_id))
        self.remove_button = self._tool_button(
            FluentIcon.CLOSE, self.tr("Remove"), self.remove_clicked
        )

        text_column = QVBoxLayout()
        text_column.setSpacing(3)
        text_column.addWidget(self.title_label)
        text_column.addLayout(self.meta_row)
        text_column.addSpacing(4)
        text_column.addWidget(self.progress_bar)
        text_column.addWidget(self.busy_bar)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(14)
        layout.addWidget(self.thumbnail)
        layout.addLayout(text_column, 1)
        layout.addWidget(self.percent_label)
        for button in (
            self.start_now_button,
            self.reveal_button,
            self.pause_button,
            self.resume_button,
            self.remove_button,
        ):
            layout.addWidget(button)
        self.update_item(item)

    def _tool_button(
        self, icon: FluentIcon, tip: str, signal: SignalInstance
    ) -> TransparentToolButton:
        button = TransparentToolButton(icon, self)
        button.setFixedSize(32, 32)
        button.setToolTip(tip)
        button.setAccessibleName(tip)
        button.installEventFilter(ToolTipFilter(button))
        button.clicked.connect(lambda: signal.emit(self.item_id))
        return button

    def grow_in(self) -> None:
        """Animate the row's height from zero so new items draw the eye."""
        duration = theme.animation_ms(GROW_MS)
        if not duration:
            return
        target = self.sizeHint().height()
        self.setMaximumHeight(0)
        self._grow = QPropertyAnimation(self, b"maximumHeight", self)
        self._grow.setDuration(duration)
        self._grow.setStartValue(0)
        self._grow.setEndValue(target)
        self._grow.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._grow.finished.connect(lambda: self.setMaximumHeight(16777215))
        self._grow.start()

    def paintEvent(self, event: object) -> None:  # noqa: N802
        """Draw the divider above every row except the first."""
        if self.y() > 0:
            painter = QPainter(self)
            painter.setPen(QColor(theme.DIVIDER_COLOR))
            painter.drawLine(0, 0, self.width(), 0)

    def update_item(self, item: DownloadItem) -> None:
        """Show the item's current state.

        Args:
            item: Item to show.
        """
        status = item.status
        self.title_label.setText(item.title or item.url)
        self.title_label.setToolTip(item.title or item.url)
        self._set_meta(item)

        in_progress = status in (DownloadStatus.DOWNLOADING, DownloadStatus.PAUSED)
        self.progress_bar.setVisible(in_progress)
        self.busy_bar.setVisible(status in (DownloadStatus.PROCESSING, DownloadStatus.FETCHING))
        self.progress_bar.setValue(round(item.progress * 100))
        self.progress_bar.setPaused(status is DownloadStatus.PAUSED)
        self.percent_label.setVisible(in_progress)
        self.percent_label.setText(f"{round(item.progress * 100)} %")

        self.pause_button.setVisible(
            status in (DownloadStatus.DOWNLOADING, DownloadStatus.PROCESSING, DownloadStatus.QUEUED)
        )
        self.resume_button.setVisible(status in (DownloadStatus.PAUSED, DownloadStatus.ERROR))
        self.start_now_button.setVisible(status is DownloadStatus.SCHEDULED)
        self.reveal_button.setVisible(status is DownloadStatus.DONE)

        if item.thumbnail_url and item.thumbnail_url != self._thumbnail_url:
            self._thumbnail_url = item.thumbnail_url
            self._thumbnails.load(item.thumbnail_url, self.thumbnail.set_pixmap)

    def meta_text(self) -> str:
        """Return the details line as plain text, for tests and accessibility."""
        return "  ".join(label.text() for label in self._meta_labels)

    def _set_meta(self, item: DownloadItem) -> None:
        now = datetime.now().astimezone()
        parts: list[tuple[str, str]] = []
        if item.site:
            parts.append((item.site, theme.MUTED_TEXT_COLOR))
        parts.append((texts.quality_label(item.quality), theme.MUTED_TEXT_COLOR))
        status = item.status
        if status is DownloadStatus.DOWNLOADING and item.speed_bps:
            parts.append((texts.speed_label(item.speed_bps), theme.MUTED_TEXT_COLOR))
            if item.eta_s is not None:
                parts.append((texts.eta_label(item.eta_s), theme.MUTED_TEXT_COLOR))
        elif status is DownloadStatus.DONE:
            if item.size_bytes:
                parts.append((texts.size_label(item.size_bytes), theme.MUTED_TEXT_COLOR))
            parts.append((texts.status_label(item, now), theme.DONE_COLOR))
        else:
            color = {
                DownloadStatus.PAUSED: theme.PAUSED_COLOR,
                DownloadStatus.ERROR: theme.ERROR_COLOR,
            }.get(status, "#D0D0D0")
            parts.append((texts.status_label(item, now), color))
        while len(self._meta_labels) < len(parts):
            label = CaptionLabel(self)
            self.meta_row.insertWidget(len(self._meta_labels), label)
            self._meta_labels.append(label)
        for label, (text, color) in zip(self._meta_labels, parts, strict=False):
            label.setText(text)
            label.setTextColor(QColor(color), QColor(color))
            label.show()
        for label in self._meta_labels[len(parts) :]:
            label.hide()
