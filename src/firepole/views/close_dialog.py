"""Dialog shown the first time the window's close button is pressed."""

from PySide6.QtWidgets import QButtonGroup, QDialog, QWidget
from qfluentwidgets import BodyLabel, CheckBox, MessageBoxBase, RadioButton, SubtitleLabel

from firepole.domain.models import CloseAction


class CloseDialog(MessageBoxBase):
    """Asks whether closing quits Firepole or keeps it running in the tray."""

    def __init__(self, parent: QWidget) -> None:
        """Create the dialog.

        Args:
            parent: Window the dialog covers.
        """
        super().__init__(parent)
        self.title_label = SubtitleLabel(self.tr("Close Firepole?"), self)
        self.body_label = BodyLabel(
            self.tr("Downloads in progress are paused and continue next time you open Firepole."),
            self,
        )
        self.body_label.setWordWrap(True)
        self.quit_radio = RadioButton(self.tr("Quit Firepole"), self)
        self.tray_radio = RadioButton(self.tr("Keep running next to the clock"), self)
        self.tray_radio.setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.quit_radio)
        group.addButton(self.tray_radio)
        self.remember_check = CheckBox(self.tr("Remember my choice"), self)

        self.viewLayout.addWidget(self.title_label)
        self.viewLayout.addWidget(self.body_label)
        self.viewLayout.addWidget(self.quit_radio)
        self.viewLayout.addWidget(self.tray_radio)
        self.viewLayout.addSpacing(8)
        self.viewLayout.addWidget(self.remember_check)
        self.yesButton.setText(self.tr("OK"))
        self.cancelButton.setText(self.tr("Cancel"))
        self.widget.setMinimumWidth(400)

    def choice(self) -> tuple[CloseAction, bool]:
        """Return the selected action and whether to remember it."""
        action = CloseAction.QUIT if self.quit_radio.isChecked() else CloseAction.TRAY
        return action, self.remember_check.isChecked()

    def result_choice(self) -> tuple[CloseAction, bool] | None:
        """Return the choice if the dialog was confirmed, otherwise ``None``."""
        if self.result() != QDialog.DialogCode.Accepted:
            return None
        return self.choice()

    @staticmethod
    def ask(parent: QWidget) -> tuple[CloseAction, bool] | None:
        """Show the dialog and return the confirmed choice, or ``None`` if cancelled.

        Args:
            parent: Window the dialog covers.
        """
        dialog = CloseDialog(parent)
        dialog.exec()
        return dialog.result_choice()
