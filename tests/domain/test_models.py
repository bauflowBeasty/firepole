from datetime import UTC, datetime
from pathlib import Path

from firepole.domain.models import DownloadStatus, Quality, new_item

NOW = datetime(2026, 12, 4, 20, 0, tzinfo=UTC)


def test_new_item_defaults() -> None:
    item = new_item("https://x.test/v", Quality.BEST, Path("C:/v"), order=3, now=NOW)
    assert item.status is DownloadStatus.FETCHING
    assert item.progress == 0.0
    assert item.order == 3
    assert item.created_at == NOW
    assert len(item.id) == 32
    int(item.id, 16)


def test_is_active() -> None:
    item = new_item("https://x.test/v", Quality.BEST, Path("C:/v"), order=0, now=NOW)
    for status in DownloadStatus:
        item.status = status
        expected = status in (DownloadStatus.DOWNLOADING, DownloadStatus.PROCESSING)
        assert item.is_active is expected
    item.status = DownloadStatus.DONE
    assert item.is_finished
