"""User-facing text for domain values, translated through Qt."""

from collections.abc import Sequence
from datetime import datetime

from PySide6.QtCore import QCoreApplication, QDate, QLocale

from firepole.domain.models import DownloadItem, DownloadStatus, ErrorKind, Quality
from firepole.presenters.messages import MessageKey
from firepole.presenters.shell_presenter import TrayNotice

_KB = 1024
_MB = 1024 * 1024
_GB = 1024 * 1024 * 1024


def _number(value: float) -> str:
    return QLocale().toString(value, "f", 1)


def quality_label(quality: Quality) -> str:
    """Name of a quality option."""
    if quality is Quality.BEST:
        return QCoreApplication.translate("Texts", "Best quality")
    if quality is Quality.AUDIO_MP3:
        return QCoreApplication.translate("Texts", "Audio only (MP3)")
    return f"{quality.value}p"


def speed_label(bps: float | None) -> str:
    """Download speed such as ``4.2 MB/s``; empty when unknown."""
    if bps is None:
        return ""
    if bps >= _MB:
        return f"{_number(bps / _MB)} MB/s"
    if bps >= _KB:
        return f"{_number(bps / _KB)} KB/s"
    return f"{int(bps)} B/s"


def size_label(size: int | None) -> str:
    """File size such as ``48.0 MB``; empty when unknown."""
    if size is None:
        return ""
    if size >= _GB:
        return f"{_number(size / _GB)} GB"
    if size >= _MB:
        return f"{_number(size / _MB)} MB"
    return f"{_number(size / _KB)} KB"


def eta_label(seconds: int | None) -> str:
    """Remaining time such as ``3 min left``; empty when unknown."""
    if seconds is None:
        return ""
    if seconds < 60:
        return QCoreApplication.translate("Texts", "{s} s left").format(s=seconds)
    if seconds < 3600:
        return QCoreApplication.translate("Texts", "{m} min left").format(m=seconds // 60)
    return QCoreApplication.translate("Texts", "{h} h {m} min left").format(
        h=seconds // 3600, m=seconds % 3600 // 60
    )


def scheduled_label(when: datetime, now: datetime) -> str:
    """Start time such as ``Starts today at 23:00``."""
    local = when.astimezone(now.tzinfo)
    time = local.strftime("%H:%M")
    if local.date() == now.date():
        return QCoreApplication.translate("Texts", "Starts today at {time}").format(time=time)
    day = QLocale().toString(QDate(local.year, local.month, local.day), "MMM d")
    return QCoreApplication.translate("Texts", "Starts {day} at {time}").format(day=day, time=time)


def error_label(kind: ErrorKind | None) -> str:
    """Explanation of why a download failed and what to do about it."""
    if kind is ErrorKind.UNSUPPORTED_URL:
        return QCoreApplication.translate("Texts", "This site is not supported")
    if kind is ErrorKind.EXTRACTION:
        return QCoreApplication.translate(
            "Texts", "Could not read this video. Try updating the download engine in Settings."
        )
    if kind is ErrorKind.NETWORK:
        return QCoreApplication.translate("Texts", "Network problem. Check your connection.")
    return QCoreApplication.translate("Texts", "Download failed")


def status_label(item: DownloadItem, now: datetime) -> str:
    """Short description of an item's state."""
    status = item.status
    if status is DownloadStatus.SCHEDULED and item.scheduled_at is not None:
        return scheduled_label(item.scheduled_at, now)
    if status is DownloadStatus.ERROR:
        return error_label(item.error)
    labels = {
        DownloadStatus.FETCHING: QCoreApplication.translate("Texts", "Getting details"),
        DownloadStatus.QUEUED: QCoreApplication.translate("Texts", "Waiting"),
        DownloadStatus.SCHEDULED: QCoreApplication.translate("Texts", "Scheduled"),
        DownloadStatus.DOWNLOADING: QCoreApplication.translate("Texts", "Downloading"),
        DownloadStatus.PROCESSING: QCoreApplication.translate("Texts", "Processing"),
        DownloadStatus.PAUSED: QCoreApplication.translate("Texts", "Paused"),
        DownloadStatus.DONE: QCoreApplication.translate("Texts", "Downloaded"),
    }
    return labels[status]


def summary_label(items: Sequence[DownloadItem]) -> str:
    """Queue summary such as ``1 downloading, 1 paused, 1 scheduled``."""

    def count(*statuses: DownloadStatus) -> int:
        return sum(1 for i in items if i.status in statuses)

    parts = [
        (
            count(DownloadStatus.DOWNLOADING, DownloadStatus.PROCESSING),
            QCoreApplication.translate("Texts", "{n} downloading"),
        ),
        (
            count(DownloadStatus.QUEUED, DownloadStatus.FETCHING),
            QCoreApplication.translate("Texts", "{n} waiting"),
        ),
        (count(DownloadStatus.PAUSED), QCoreApplication.translate("Texts", "{n} paused")),
        (count(DownloadStatus.SCHEDULED), QCoreApplication.translate("Texts", "{n} scheduled")),
        (count(DownloadStatus.ERROR), QCoreApplication.translate("Texts", "{n} failed")),
    ]
    text = ", ".join(template.format(n=n) for n, template in parts if n)
    return text or QCoreApplication.translate("Texts", "Nothing in the queue")


def message_text(key: MessageKey, detail: str = "") -> str:
    """Text of a notification requested by a presenter."""
    if key is MessageKey.INVALID_URL:
        return QCoreApplication.translate(
            "Texts", "That doesn't look like a link. Copy the address of the video and paste it."
        )
    if key is MessageKey.ALREADY_IN_QUEUE:
        return QCoreApplication.translate("Texts", "This link is already in the queue.")
    if key is MessageKey.FOLDER_UNAVAILABLE:
        return QCoreApplication.translate(
            "Texts", "Can't save to {folder}. Choose another folder."
        ).format(folder=detail)
    return QCoreApplication.translate("Texts", "Could not download {title}.").format(
        title=detail or QCoreApplication.translate("Texts", "the video")
    )


def tray_notice_text(notice: TrayNotice, detail: str = "") -> tuple[str, str]:
    """Title and body of a tray notification."""
    if notice is TrayNotice.STILL_RUNNING:
        return (
            QCoreApplication.translate("Texts", "Firepole is still running"),
            QCoreApplication.translate(
                "Texts", "It's next to the clock. Quit from there or change this in Settings."
            ),
        )
    return (QCoreApplication.translate("Texts", "Download finished"), detail)
