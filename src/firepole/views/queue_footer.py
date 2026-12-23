"""Queue-wide controls at the bottom of the queue page."""

from PySide6.QtCore import QSignalBlocker, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QSizePolicy, QWidget
from qfluentwidgets import (
    BodyLabel,
    CaptionLabel,
    CheckBox,
    ComboBox,
    CompactSpinBox,
    FluentIcon,
    PushButton,
)

from firepole.views import theme

SPEED_LIMITS_KBPS: list[int | None] = [None, 512, 1024, 2048, 5120, 10240]
MIN_PARALLEL = 1
MAX_PARALLEL = 10


class QueueFooter(QWidget):
    """Summary, parallel downloads, speed limit and pause-all controls."""

    parallel_changed = Signal(bool, int)
    speed_limit_changed = Signal(object)
    pause_all_clicked = Signal()
    resume_all_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """Create the footer.

        Args:
            parent: Parent widget.
        """
        super().__init__(parent)
        self._all_paused = False

        self.summary_label = CaptionLabel(self)
        self.summary_label.setTextColor(theme.MUTED_TEXT_COLOR, theme.MUTED_TEXT_COLOR)
        # The summary gives way to the controls when the window is narrow.
        self.summary_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

        self.parallel_check = CheckBox(self.tr("Several at once"), self)
        self.parallel_check.toggled.connect(self._emit_parallel)
        self.max_label = BodyLabel(self.tr("Maximum"), self)
        self.max_spin = CompactSpinBox(self)
        self.max_spin.setRange(MIN_PARALLEL, MAX_PARALLEL)
        self.max_spin.setAccessibleName(self.tr("Maximum downloads at once"))
        self.max_spin.valueChanged.connect(self._emit_parallel)

        divider = QFrame(self)
        divider.setFixedSize(1, 20)
        divider.setStyleSheet(f"background: {theme.PLACEHOLDER_COLOR};")

        self.speed_box = ComboBox(self)
        for kbps in SPEED_LIMITS_KBPS:
            self.speed_box.addItem(self._speed_text(kbps), userData=kbps)
        self.speed_box.setAccessibleName(self.tr("Speed limit"))
        self.speed_box.currentIndexChanged.connect(
            lambda _i: self.speed_limit_changed.emit(self.speed_box.currentData())
        )

        self.pause_button = PushButton(FluentIcon.PAUSE, self.tr("Pause all"), self)
        self.pause_button.clicked.connect(self._toggle_pause)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(self.summary_label, 1)
        layout.addWidget(self.parallel_check)
        layout.addWidget(self.max_label)
        layout.addWidget(self.max_spin)
        layout.addWidget(divider)
        layout.addWidget(self.speed_box)
        layout.addWidget(self.pause_button)

    def _speed_text(self, kbps: int | None) -> str:
        if kbps is None:
            return self.tr("No speed limit")
        if kbps >= 1024:
            return self.tr("{n} MB/s").format(n=kbps // 1024)
        return self.tr("{n} KB/s").format(n=kbps)

    def set_state(
        self,
        parallel_enabled: bool,
        max_parallel: int,
        speed_limit_kbps: int | None,
        all_paused: bool,
    ) -> None:
        """Show the current queue settings without emitting change signals.

        Args:
            parallel_enabled: Whether several downloads may run at once.
            max_parallel: Maximum simultaneous downloads.
            speed_limit_kbps: Speed limit, or ``None``.
            all_paused: Whether the queue is paused.
        """
        blockers = [QSignalBlocker(w) for w in (self.parallel_check, self.max_spin, self.speed_box)]
        self.parallel_check.setChecked(parallel_enabled)
        self.max_spin.setValue(max_parallel)
        self.max_spin.setEnabled(parallel_enabled)
        self.max_label.setEnabled(parallel_enabled)
        index = self.speed_box.findData(speed_limit_kbps)
        if index < 0:
            self.speed_box.addItem(self._speed_text(speed_limit_kbps), userData=speed_limit_kbps)
            index = self.speed_box.count() - 1
        self.speed_box.setCurrentIndex(index)
        del blockers
        self._all_paused = all_paused
        if all_paused:
            self.pause_button.setText(self.tr("Resume all"))
            self.pause_button.setIcon(FluentIcon.PLAY)
        else:
            self.pause_button.setText(self.tr("Pause all"))
            self.pause_button.setIcon(FluentIcon.PAUSE)

    def set_summary(self, text: str) -> None:
        """Show the queue summary.

        Args:
            text: Summary text.
        """
        self.summary_label.setText(text)
        self.summary_label.setToolTip(text)

    def _emit_parallel(self) -> None:
        enabled = self.parallel_check.isChecked()
        self.max_spin.setEnabled(enabled)
        self.max_label.setEnabled(enabled)
        self.parallel_changed.emit(enabled, self.max_spin.value())

    def _toggle_pause(self) -> None:
        if self._all_paused:
            self.resume_all_clicked.emit()
        else:
            self.pause_all_clicked.emit()
