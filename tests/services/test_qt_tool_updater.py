import sys
from pathlib import Path

from pytestqt.qtbot import QtBot

from firepole.services.paths import AppPaths
from firepole.services.qt_tool_updater import QtToolUpdater
from firepole.services.repositories import JsonFile
from firepole.services.settings_store import SettingsStore


def test_cancel_stops_running_update_silently(qtbot: QtBot, tmp_path: Path) -> None:
    paths = AppPaths(tmp_path / "app", tmp_path / "data")
    updater = QtToolUpdater(paths, SettingsStore(JsonFile(paths.settings_file), tmp_path))
    outcomes: list[bool] = []
    updater._run(
        sys.executable, ["-c", "import time; time.sleep(30)"], lambda ok, _o: outcomes.append(ok)
    )
    qtbot.wait(300)
    updater.cancel()
    qtbot.wait(300)
    assert outcomes == []
    updater.cancel()
