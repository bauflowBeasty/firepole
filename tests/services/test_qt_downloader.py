import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from pytestqt.qtbot import QtBot

from firepole.domain.models import DownloadItem, ErrorKind, Quality, new_item
from firepole.services.qt_downloader import QtDownloader
from firepole.services.ytdlp_protocol import ProgressEvent

FAKE = str(Path(__file__).resolve().parents[1] / "fakes" / "fake_ytdlp.py")
NOW = datetime(2026, 12, 4, tzinfo=UTC)


class Recorder:
    def __init__(self) -> None:
        self.progress: list[ProgressEvent] = []
        self.processing: list[str] = []
        self.finished: list[tuple[str, Path]] = []
        self.failed: list[tuple[str, ErrorKind, str]] = []

    def download_progress(self, item_id: str, event: ProgressEvent) -> None:
        self.progress.append(event)

    def download_processing(self, item_id: str) -> None:
        self.processing.append(item_id)

    def download_finished(self, item_id: str, file_path: Path) -> None:
        self.finished.append((item_id, file_path))

    def download_failed(self, item_id: str, kind: ErrorKind, detail: str) -> None:
        self.failed.append((item_id, kind, detail))


def make(tmp_path: Path, url: str) -> tuple[QtDownloader, Recorder, DownloadItem]:
    downloader = QtDownloader(lambda: [sys.executable, FAKE], tmp_path)
    recorder = Recorder()
    downloader.set_listener(recorder)
    return downloader, recorder, new_item(url, Quality.BEST, tmp_path, 0, NOW)


def pid_alive(pid: int) -> bool:
    out = subprocess.run(
        ["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True
    ).stdout
    return str(pid) in out


def test_downloader_reports_progress_and_finish(qtbot: QtBot, tmp_path: Path) -> None:
    downloader, recorder, item = make(tmp_path, "https://x.test/v")
    downloader.start(item, "Video", None)
    qtbot.waitUntil(lambda: bool(recorder.finished), timeout=10000)
    assert recorder.finished[0][1] == tmp_path / "Video.mp4"
    assert (tmp_path / "Video.mp4").exists()
    assert recorder.progress[-1] == ProgressEvent(500, 500, 1000.0, 0)
    assert recorder.processing == [item.id]
    assert downloader.running_ids() == set()


def test_downloader_failure_is_classified(qtbot: QtBot, tmp_path: Path) -> None:
    downloader, recorder, item = make(tmp_path, "https://x.test/fail")
    downloader.start(item, "Video", None)
    qtbot.waitUntil(lambda: bool(recorder.failed), timeout=10000)
    assert recorder.failed[0][1] is ErrorKind.EXTRACTION
    assert "Unable to extract" in recorder.failed[0][2]


def test_downloader_stop_is_silent_and_kills(qtbot: QtBot, tmp_path: Path) -> None:
    downloader, recorder, item = make(tmp_path, "https://x.test/slow")
    downloader.start(item, "Video", None)
    qtbot.waitUntil(lambda: bool(recorder.progress), timeout=10000)
    pid = downloader.process_id(item.id)
    assert pid is not None
    downloader.stop(item.id)
    qtbot.waitUntil(lambda: downloader.running_ids() == set(), timeout=5000)
    qtbot.wait(300)
    assert recorder.failed == []
    assert recorder.finished == []
    assert not pid_alive(pid)


def test_downloader_stop_all(qtbot: QtBot, tmp_path: Path) -> None:
    downloader, recorder, first = make(tmp_path, "https://x.test/slow1")
    second = new_item("https://x.test/slow2", Quality.BEST, tmp_path, 1, NOW)
    downloader.start(first, "A", None)
    downloader.start(second, "B", None)
    qtbot.waitUntil(lambda: len(recorder.progress) >= 2, timeout=10000)
    pids = [downloader.process_id(first.id), downloader.process_id(second.id)]
    downloader.stop_all()
    assert downloader.running_ids() == set()
    assert recorder.failed == []
    assert not any(pid_alive(p) for p in pids if p)


def test_downloader_restart_right_after_stop(qtbot: QtBot, tmp_path: Path) -> None:
    downloader, recorder, item = make(tmp_path, "https://x.test/slow")
    downloader.start(item, "Video", None)
    qtbot.waitUntil(lambda: bool(recorder.progress), timeout=10000)
    old_pid = downloader.process_id(item.id)
    downloader.stop(item.id)
    downloader.start(item, "Video", None)
    new_pid = downloader.process_id(item.id)
    assert new_pid is not None and new_pid != old_pid
    qtbot.wait(500)
    assert downloader.running_ids() == {item.id}
    downloader.stop_all()


def test_downloader_reads_accented_file_names(qtbot: QtBot, tmp_path: Path) -> None:
    downloader, recorder, item = make(tmp_path, "https://x.test/v")
    downloader.start(item, "Canción", None)
    qtbot.waitUntil(lambda: bool(recorder.finished), timeout=10000)
    assert recorder.finished[0][1] == tmp_path / "Canción.mp4"


def test_downloader_uses_the_current_command_for_each_start(qtbot: QtBot, tmp_path: Path) -> None:
    command = [str(tmp_path / "missing.exe")]
    downloader = QtDownloader(lambda: command, tmp_path)
    recorder = Recorder()
    downloader.set_listener(recorder)
    command = [sys.executable, FAKE]
    downloader.start(new_item("https://x.test/v", Quality.BEST, tmp_path, 0, NOW), "Video", None)
    qtbot.waitUntil(lambda: bool(recorder.finished), timeout=10000)
