import sys
from pathlib import Path

from pytestqt.qtbot import QtBot

from firepole.domain.models import ErrorKind
from firepole.services.qt_metadata import QtMetadataFetcher
from firepole.services.ytdlp_protocol import Metadata

FAKE = str(Path(__file__).resolve().parents[1] / "fakes" / "fake_ytdlp.py")


class Recorder:
    def __init__(self) -> None:
        self.ready: list[tuple[str, Metadata]] = []
        self.failed: list[tuple[str, ErrorKind, str]] = []

    def metadata_ready(self, item_id: str, metadata: Metadata) -> None:
        self.ready.append((item_id, metadata))

    def metadata_failed(self, item_id: str, kind: ErrorKind, detail: str) -> None:
        self.failed.append((item_id, kind, detail))


def make() -> tuple[QtMetadataFetcher, Recorder]:
    fetcher = QtMetadataFetcher(lambda: [sys.executable, FAKE])
    recorder = Recorder()
    fetcher.set_listener(recorder)
    return fetcher, recorder


def test_metadata_ready(qtbot: QtBot) -> None:
    fetcher, recorder = make()
    fetcher.fetch("id1", "https://x.test/v")
    qtbot.waitUntil(lambda: bool(recorder.ready), timeout=10000)
    assert recorder.ready == [("id1", Metadata("Fake title", "Fake", None))]


def test_metadata_unsupported(qtbot: QtBot) -> None:
    fetcher, recorder = make()
    fetcher.fetch("id1", "https://x.test/unsupported")
    qtbot.waitUntil(lambda: bool(recorder.failed), timeout=10000)
    assert recorder.failed[0][:2] == ("id1", ErrorKind.UNSUPPORTED_URL)


def test_metadata_cancel_is_silent(qtbot: QtBot) -> None:
    fetcher, recorder = make()
    fetcher.fetch("id1", "https://x.test/v")
    fetcher.cancel("id1")
    qtbot.wait(1500)
    assert recorder.ready == [] and recorder.failed == []


def test_metadata_cancel_all_stops_every_process(qtbot: QtBot) -> None:
    fetcher, recorder = make()
    fetcher.fetch("a", "https://x.test/1")
    fetcher.fetch("b", "https://x.test/2")
    fetcher.cancel_all()
    qtbot.wait(500)
    assert recorder.ready == []
