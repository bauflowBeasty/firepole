import uuid
import winreg
from pathlib import Path

from pytestqt.qtbot import QtBot

from firepole.services.autostart import WindowsAutostart
from firepole.services.qt_platform import QtClock, QtTicker, explorer_select_command
from firepole.services.single_instance import SingleInstance

TEST_KEY = r"Software\FirepoleTest\Run"


def read_value() -> str | None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, TEST_KEY) as key:
            return str(winreg.QueryValueEx(key, "Firepole")[0])
    except FileNotFoundError:
        return None


def test_autostart_writes_and_removes_value(tmp_path: Path) -> None:
    exe = tmp_path / "Firepole.exe"
    autostart = WindowsAutostart(exe, key_path=TEST_KEY)
    try:
        assert autostart.is_supported()
        autostart.set_enabled(True)
        assert read_value() == f'"{exe}" --minimized'
        autostart.set_enabled(False)
        assert read_value() is None
        autostart.set_enabled(False)
    finally:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, TEST_KEY)
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r"Software\FirepoleTest")


def test_autostart_unsupported_in_dev() -> None:
    assert not WindowsAutostart(None).is_supported()


def test_single_instance_second_activates_first(qtbot: QtBot) -> None:
    key = f"firepole-test-{uuid.uuid4().hex}"
    first = SingleInstance(key)
    activated: list[bool] = []
    first.set_on_activate(lambda: activated.append(True))
    assert first.try_acquire()
    second = SingleInstance(key)
    assert not second.try_acquire()
    qtbot.waitUntil(lambda: activated == [True], timeout=3000)
    first.release()


def test_qt_ticker_calls_back(qtbot: QtBot) -> None:
    calls: list[int] = []
    ticker = QtTicker()
    ticker.start(10, lambda: calls.append(1))
    qtbot.waitUntil(lambda: len(calls) >= 2, timeout=2000)


def test_qt_clock_is_timezone_aware() -> None:
    assert QtClock().now().tzinfo is not None


def test_explorer_select_command_quotes_only_the_path() -> None:
    path = Path("C:/Users/me/Videos/Firepole/Me at the zoo.mp4")
    assert explorer_select_command(path) == (
        r'explorer /select,"C:\Users\me\Videos\Firepole\Me at the zoo.mp4"'
    )


def test_single_instance_wakes_racing_instance_when_listen_fails(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    guard = SingleInstance(f"firepole-test-{uuid.uuid4().hex}")
    attempts = iter([False, True])
    monkeypatch.setattr(guard, "_wake_existing", lambda: next(attempts))
    monkeypatch.setattr("firepole.services.single_instance.QLocalServer.listen", lambda *_a: False)
    assert guard.try_acquire() is False
