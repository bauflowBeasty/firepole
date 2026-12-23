from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot

from firepole.domain.models import CloseAction
from firepole.views.close_dialog import CloseDialog

HOSTS: list[QWidget] = []


def make(qtbot: QtBot) -> CloseDialog:
    host = QWidget()
    host.resize(800, 600)
    qtbot.addWidget(host)
    HOSTS.append(host)
    return CloseDialog(host)


def test_close_dialog_returns_choice_and_remember(qtbot: QtBot) -> None:
    dialog = make(qtbot)
    dialog.tray_radio.setChecked(True)
    dialog.remember_check.setChecked(True)
    assert dialog.choice() == (CloseAction.TRAY, True)
    dialog.quit_radio.setChecked(True)
    dialog.remember_check.setChecked(False)
    assert dialog.choice() == (CloseAction.QUIT, False)


def test_close_dialog_default_is_tray(qtbot: QtBot) -> None:
    assert make(qtbot).choice() == (CloseAction.TRAY, False)


def test_close_dialog_cancel_returns_none(qtbot: QtBot) -> None:
    dialog = make(qtbot)
    dialog.cancelButton.click()
    assert dialog.result_choice() is None


def test_close_dialog_ok_returns_choice(qtbot: QtBot) -> None:
    dialog = make(qtbot)
    dialog.quit_radio.setChecked(True)
    dialog.yesButton.click()
    qtbot.waitUntil(lambda: dialog.result_choice() == (CloseAction.QUIT, False), timeout=2000)
