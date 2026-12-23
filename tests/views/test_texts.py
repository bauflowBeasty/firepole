from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from firepole.domain.models import DownloadItem, DownloadStatus, ErrorKind, Quality, new_item
from firepole.views.i18n import available_languages
from firepole.views.texts import (
    eta_label,
    quality_label,
    size_label,
    speed_label,
    status_label,
    summary_label,
)

NOW = datetime(2026, 12, 4, 20, 0, tzinfo=UTC)


def item(status: DownloadStatus, **changes: object) -> DownloadItem:
    result = new_item("https://x.test/v", Quality.BEST, Path("C:/v"), 0, NOW)
    result.status = status
    for key, value in changes.items():
        setattr(result, key, value)
    return result


def test_eta_label(qapp: QApplication) -> None:
    assert eta_label(38) == "38 s left"
    assert eta_label(180) == "3 min left"
    assert eta_label(3900) == "1 h 5 min left"
    assert eta_label(None) == ""


def test_speed_label(qapp: QApplication) -> None:
    assert speed_label(4_400_000) == "4.2 MB/s"
    assert speed_label(900) == "900 B/s"
    assert speed_label(2048) == "2.0 KB/s"
    assert speed_label(None) == ""


def test_size_label(qapp: QApplication) -> None:
    assert size_label(48 * 1024 * 1024) == "48.0 MB"
    assert size_label(None) == ""


def test_quality_label(qapp: QApplication) -> None:
    assert quality_label(Quality.BEST) == "Best quality"
    assert quality_label(Quality.P1080) == "1080p"
    assert quality_label(Quality.AUDIO_MP3) == "Audio only (MP3)"


def test_status_label_scheduled_today_and_other_day(qapp: QApplication) -> None:
    today = item(DownloadStatus.SCHEDULED, scheduled_at=NOW.replace(hour=23))
    assert status_label(today, NOW) == "Starts today at 23:00"
    later = item(DownloadStatus.SCHEDULED, scheduled_at=NOW + timedelta(days=1, hours=3))
    assert status_label(later, NOW) == "Starts Dec 5 at 23:00"


@pytest.mark.parametrize(
    ("status", "text"),
    [
        (DownloadStatus.FETCHING, "Getting details"),
        (DownloadStatus.QUEUED, "Waiting"),
        (DownloadStatus.DOWNLOADING, "Downloading"),
        (DownloadStatus.PROCESSING, "Processing"),
        (DownloadStatus.PAUSED, "Paused"),
        (DownloadStatus.DONE, "Downloaded"),
    ],
)
def test_status_label_simple(qapp: QApplication, status: DownloadStatus, text: str) -> None:
    assert status_label(item(status), NOW) == text


@pytest.mark.parametrize(
    ("kind", "text"),
    [
        (ErrorKind.UNSUPPORTED_URL, "This site is not supported"),
        (
            ErrorKind.EXTRACTION,
            "Could not read this video. Try updating the download engine in Settings.",
        ),
        (ErrorKind.NETWORK, "Network problem. Check your connection."),
        (ErrorKind.UNKNOWN, "Download failed"),
    ],
)
def test_status_label_error_kinds(qapp: QApplication, kind: ErrorKind, text: str) -> None:
    assert status_label(item(DownloadStatus.ERROR, error=kind), NOW) == text


def test_summary_label(qapp: QApplication) -> None:
    items = [
        item(DownloadStatus.DOWNLOADING),
        item(DownloadStatus.PAUSED),
        item(DownloadStatus.SCHEDULED),
        item(DownloadStatus.DONE),
    ]
    assert summary_label(items) == "1 downloading, 1 paused, 1 scheduled"
    assert summary_label([]) == "Nothing in the queue"
    assert summary_label([item(DownloadStatus.DONE)]) == "Nothing in the queue"
    assert summary_label([item(DownloadStatus.QUEUED)] * 2) == "2 waiting"


def test_available_languages(tmp_path: Path) -> None:
    assert available_languages(tmp_path) == ["en"]
    (tmp_path / "firepole_es.qm").write_bytes(b"")
    assert available_languages(tmp_path) == ["en", "es"]
    assert available_languages(tmp_path / "missing") == ["en"]
