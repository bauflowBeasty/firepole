from datetime import UTC, datetime, timedelta
from pathlib import Path

from firepole.domain.models import DownloadItem, DownloadStatus, Quality, new_item
from firepole.domain.queue_rules import (
    next_order,
    next_to_start,
    normalize_after_restart,
    per_download_rate_bps,
    promote_due,
)

NOW = datetime(2026, 12, 4, 23, 0, tzinfo=UTC)


def make(order: int, status: DownloadStatus, scheduled_at: datetime | None = None) -> DownloadItem:
    item = new_item(f"https://x.test/{order}", Quality.BEST, Path("C:/v"), order, NOW, scheduled_at)
    item.status = status
    return item


def test_promote_due_moves_to_front() -> None:
    queued = make(0, DownloadStatus.QUEUED)
    scheduled = make(1, DownloadStatus.SCHEDULED, NOW)
    changed = promote_due([queued, scheduled], NOW)
    assert changed == [scheduled]
    assert scheduled.status is DownloadStatus.QUEUED
    assert scheduled.order == -1
    assert scheduled.scheduled_at is None


def test_promote_due_ignores_future() -> None:
    scheduled = make(1, DownloadStatus.SCHEDULED, NOW + timedelta(minutes=1))
    assert promote_due([scheduled], NOW) == []
    assert scheduled.status is DownloadStatus.SCHEDULED


def test_next_to_start_sequential() -> None:
    items = [
        make(2, DownloadStatus.QUEUED),
        make(0, DownloadStatus.QUEUED),
        make(1, DownloadStatus.QUEUED),
    ]
    result = next_to_start(items, parallel_enabled=False, max_parallel=3)
    assert [i.order for i in result] == [0]


def test_next_to_start_respects_active() -> None:
    items = [make(0, DownloadStatus.DOWNLOADING), make(1, DownloadStatus.PROCESSING)]
    items += [make(n, DownloadStatus.QUEUED) for n in range(2, 6)]
    result = next_to_start(items, parallel_enabled=True, max_parallel=3)
    assert [i.order for i in result] == [2]


def test_next_to_start_never_negative() -> None:
    items = [make(n, DownloadStatus.DOWNLOADING) for n in range(3)] + [
        make(3, DownloadStatus.QUEUED)
    ]
    assert next_to_start(items, parallel_enabled=True, max_parallel=1) == []


def test_normalize_after_restart() -> None:
    downloading = make(0, DownloadStatus.DOWNLOADING)
    downloading.progress = 0.4
    downloading.speed_bps = 100.0
    downloading.eta_s = 5
    paused = make(1, DownloadStatus.PAUSED)
    done = make(2, DownloadStatus.DONE)
    fetching = make(3, DownloadStatus.FETCHING)
    normalize_after_restart([downloading, paused, done, fetching])
    assert downloading.status is DownloadStatus.QUEUED
    assert downloading.progress == 0.4
    assert downloading.speed_bps is None and downloading.eta_s is None
    assert paused.status is DownloadStatus.PAUSED
    assert done.status is DownloadStatus.DONE
    assert fetching.status is DownloadStatus.FETCHING


def test_per_download_rate() -> None:
    assert per_download_rate_bps(None, 2) is None
    assert per_download_rate_bps(1000, 2) == 512000
    assert per_download_rate_bps(1, 4) == 1024
    assert per_download_rate_bps(1000, 0) == 1024000


def test_next_order() -> None:
    assert next_order([]) == 0
    assert next_order([make(4, DownloadStatus.QUEUED), make(-2, DownloadStatus.QUEUED)]) == 5
