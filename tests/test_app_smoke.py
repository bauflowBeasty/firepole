import os
import uuid
from pathlib import Path

from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from firepole.app import build
from firepole.services.paths import AppPaths

os.environ.setdefault("FIREPOLE_NO_ANIMATIONS", "1")


def test_app_builds_and_quits(qapp: QApplication, qtbot: QtBot, tmp_path: Path) -> None:
    paths = AppPaths(app_root=tmp_path / "app", data_dir=tmp_path / "data")
    key = f"firepole-test-{uuid.uuid4().hex}"
    application = build(qapp, minimized=True, paths=paths, instance_key=key)
    assert application is not None
    qtbot.addWidget(application.window)
    assert application.window.stackedWidget.count() == 4
    assert not application.window.isVisible()
    assert build(qapp, minimized=True, paths=paths, instance_key=key) is None
    application.shell_presenter.quit_requested()
    assert (tmp_path / "data" / "queue.json").exists()
