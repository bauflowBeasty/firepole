"""Dialog to pick when a download starts."""

from datetime import datetime, timedelta

from PySide6.QtCore import QDate, QTime
from PySide6.QtWidgets import QHBoxLayout, QWidget
from qfluentwidgets import CalendarPicker, CaptionLabel, MessageBoxBase, SubtitleLabel, TimePicker

from firepole.views import theme


class ScheduleDialog(MessageBoxBase):
    """Asks for a future date and time."""

    def __init__(self, parent: QWidget, initial: datetime | None = None) -> None:
        """Create the dialog.

        Args:
            parent: Window the dialog covers.
            initial: Preselected time; defaults to the next full hour.
        """
        super().__init__(parent)
        now = datetime.now().astimezone()
        start = initial or (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
        self.title_label = SubtitleLabel(self.tr("Schedule download"), self)
        self.date_picker = CalendarPicker(self)
        self.date_picker.setDate(QDate(start.year, start.month, start.day))
        self.time_picker = TimePicker(self)
        self.time_picker.setTime(QTime(start.hour, start.minute))
        self.error_label = CaptionLabel(self.tr("Pick a time in the future"), self)
        self.error_label.setTextColor(theme.ERROR_COLOR, theme.ERROR_COLOR)
        self.error_label.hide()

        pickers = QHBoxLayout()
        pickers.setSpacing(8)
        pickers.addWidget(self.date_picker)
        pickers.addWidget(self.time_picker)
        self.viewLayout.addWidget(self.title_label)
        self.viewLayout.addLayout(pickers)
        self.viewLayout.addWidget(self.error_label)
        self.yesButton.setText(self.tr("Schedule"))
        self.cancelButton.setText(self.tr("Cancel"))
        self.widget.setMinimumWidth(360)

    def selected(self) -> datetime:
        """Return the chosen local time, timezone-aware."""
        date = self.date_picker.date
        time = self.time_picker.time
        return datetime(
            date.year(), date.month(), date.day(), time.hour(), time.minute()
        ).astimezone()

    def validate(self) -> bool:
        """Accept only times in the future."""
        valid = self.selected() > datetime.now().astimezone()
        self.error_label.setVisible(not valid)
        return valid

    @staticmethod
    def ask(parent: QWidget, initial: datetime | None = None) -> datetime | None:
        """Show the dialog and return the chosen time, or ``None`` if cancelled.

        Args:
            parent: Window the dialog covers.
            initial: Preselected time.
        """
        dialog = ScheduleDialog(parent, initial)
        return dialog.selected() if dialog.exec() else None
