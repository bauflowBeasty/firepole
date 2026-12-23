"""Link field and its options at the top of the queue page."""

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QVBoxLayout, QWidget
from qfluentwidgets import (
    CaptionLabel,
    ComboBox,
    FluentIcon,
    LineEdit,
    PrimaryPushButton,
    ToolButton,
    ToolTipFilter,
    TransparentToolButton,
)

from firepole.domain.models import Quality
from firepole.views import texts, theme
from firepole.views.schedule_dialog import ScheduleDialog


class AddBar(QWidget):
    """Collects a link, its quality, an optional folder and an optional start time."""

    add_requested = Signal(str, object, object, object)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Create the bar.

        Args:
            parent: Parent widget.
        """
        super().__init__(parent)
        self._default_folder = Path()
        self._default_quality = Quality.BEST
        self._folder: Path | None = None
        self._scheduled_at: datetime | None = None

        self.url_edit = LineEdit(self)
        self.url_edit.setPlaceholderText(self.tr("Paste a video link"))
        self.url_edit.setClearButtonEnabled(True)
        self.url_edit.setAccessibleName(self.tr("Video link"))
        self.url_edit.returnPressed.connect(self._submit)

        self.quality_box = ComboBox(self)
        for quality in Quality:
            self.quality_box.addItem(texts.quality_label(quality), userData=quality)
        self.quality_box.setAccessibleName(self.tr("Quality"))

        self.folder_button = self._option_button(
            FluentIcon.FOLDER, self.tr("Save this video to another folder")
        )
        self.folder_button.clicked.connect(self._choose_folder)
        self.schedule_button = self._option_button(FluentIcon.DATE_TIME, self.tr("Schedule"))
        self.schedule_button.clicked.connect(self._choose_time)

        self.download_button = PrimaryPushButton(FluentIcon.DOWNLOAD, self.tr("Download"), self)
        self.download_button.clicked.connect(self._submit)

        self.folder_label = CaptionLabel(self)
        self.folder_label.setTextColor(theme.MUTED_TEXT_COLOR, theme.MUTED_TEXT_COLOR)
        self.schedule_label = CaptionLabel(self)
        self.clear_schedule_button = TransparentToolButton(FluentIcon.CLOSE, self)
        self.clear_schedule_button.setFixedSize(20, 20)
        self.clear_schedule_button.setToolTip(self.tr("Don't schedule"))
        self.clear_schedule_button.setAccessibleName(self.tr("Don't schedule"))
        self.clear_schedule_button.clicked.connect(lambda: self._set_schedule(None))

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self.url_edit, 1)
        row.addWidget(self.quality_box)
        row.addWidget(self.folder_button)
        row.addWidget(self.schedule_button)
        row.addWidget(self.download_button)

        caption = QHBoxLayout()
        caption.setSpacing(16)
        caption.addWidget(self.folder_label)
        caption.addWidget(self.schedule_label)
        caption.addWidget(self.clear_schedule_button)
        caption.addStretch(1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addLayout(row)
        layout.addLayout(caption)
        self._set_schedule(None)

    def _option_button(self, icon: FluentIcon, tip: str) -> ToolButton:
        button = ToolButton(icon, self)
        button.setToolTip(tip)
        button.setAccessibleName(tip)
        button.installEventFilter(ToolTipFilter(button))
        return button

    def set_defaults(self, folder: Path, quality: Quality) -> None:
        """Show the default folder and preselect the default quality.

        Args:
            folder: Default download folder.
            quality: Default quality.
        """
        picked = self.quality_box.currentData()
        follows_default = picked is None or picked == self._default_quality
        self._default_folder = folder
        self._default_quality = quality
        if follows_default:
            self.quality_box.setCurrentIndex(self.quality_box.findData(quality))
        self._update_folder_label()

    def reset(self) -> None:
        """Empty the field and drop the per-video options after a link was added."""
        self.url_edit.clear()
        self._folder = None
        self.quality_box.setCurrentIndex(self.quality_box.findData(self._default_quality))
        self._set_schedule(None)
        self._update_folder_label()

    def focus_and_paste(self) -> None:
        """Move focus to the link field and paste the clipboard into it."""
        self.url_edit.setFocus()
        self.url_edit.selectAll()
        self.url_edit.paste()

    def _submit(self) -> None:
        self.add_requested.emit(
            self.url_edit.text(), self.quality_box.currentData(), self._folder, self._scheduled_at
        )

    def _choose_folder(self) -> None:
        start = str(self._folder or self._default_folder)
        chosen = QFileDialog.getExistingDirectory(self, self.tr("Save this video to"), start)
        if chosen:
            self._folder = Path(chosen)
            self._update_folder_label()

    def _choose_time(self) -> None:
        chosen = ScheduleDialog.ask(self.window(), self._scheduled_at)
        if chosen is not None:
            self._set_schedule(chosen)

    def _set_schedule(self, when: datetime | None) -> None:
        self._scheduled_at = when
        if when is None:
            self.schedule_label.hide()
            self.clear_schedule_button.hide()
            return
        self.schedule_label.setText(texts.scheduled_label(when, datetime.now().astimezone()))
        self.schedule_label.show()
        self.clear_schedule_button.show()

    def _update_folder_label(self) -> None:
        folder = self._folder or self._default_folder
        self.folder_label.setText(self.tr("Saves to {folder}").format(folder=folder))
