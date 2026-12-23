"""Pure rules that decide the order and pace of the download queue."""

from collections.abc import Sequence
from datetime import datetime

from firepole.domain.models import DownloadItem, DownloadStatus

MIN_RATE_BPS = 1024


def next_order(items: Sequence[DownloadItem]) -> int:
    """Return the order value that places a new item at the end of the queue.

    Args:
        items: Every item in the queue.

    Returns:
        One more than the highest order, or 0 for an empty queue.
    """
    return max((i.order for i in items), default=-1) + 1


def promote_due(items: Sequence[DownloadItem], now: datetime) -> list[DownloadItem]:
    """Move scheduled items whose time has come to the front of the queue.

    Args:
        items: Every item in the queue.
        now: Current time.

    Returns:
        The items that changed, now ``QUEUED`` and without a schedule.
    """
    due = [
        i
        for i in items
        if i.status is DownloadStatus.SCHEDULED and i.scheduled_at and i.scheduled_at <= now
    ]
    for item in due:
        item.order = min(i.order for i in items) - 1
        item.status = DownloadStatus.QUEUED
        item.scheduled_at = None
    return due


def next_to_start(
    items: Sequence[DownloadItem], parallel_enabled: bool, max_parallel: int
) -> list[DownloadItem]:
    """Pick the queued items that may start now.

    Args:
        items: Every item in the queue.
        parallel_enabled: Whether several downloads may run at once.
        max_parallel: Maximum simultaneous downloads when parallel is enabled.

    Returns:
        Queued items in queue order, as many as free slots allow.
    """
    limit = max_parallel if parallel_enabled else 1
    free = max(0, limit - sum(1 for i in items if i.is_active))
    queued = sorted((i for i in items if i.status is DownloadStatus.QUEUED), key=lambda i: i.order)
    return queued[:free]


def normalize_after_restart(items: Sequence[DownloadItem]) -> None:
    """Requeue items that were running when the app stopped, keeping their progress.

    Args:
        items: Every item in the queue; changed in place.
    """
    for item in items:
        if item.is_active:
            item.status = DownloadStatus.QUEUED
        item.speed_bps = None
        item.eta_s = None


def per_download_rate_bps(speed_limit_kbps: int | None, active_count: int) -> int | None:
    """Split the total speed limit evenly between running downloads.

    Args:
        speed_limit_kbps: Total limit in KB/s, or ``None`` for no limit.
        active_count: Downloads that share the limit.

    Returns:
        Bytes per second for each download, never below 1 KB/s, or ``None`` for no limit.
    """
    if speed_limit_kbps is None:
        return None
    return max(MIN_RATE_BPS, speed_limit_kbps * 1024 // max(1, active_count))
