"""Core data types shared by every layer."""

import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path


class Quality(StrEnum):
    """Requested output quality for a download."""

    BEST = "best"
    P2160 = "2160"
    P1440 = "1440"
    P1080 = "1080"
    P720 = "720"
    P480 = "480"
    AUDIO_MP3 = "audio_mp3"


class DownloadStatus(StrEnum):
    """Lifecycle state of a download."""

    FETCHING = "fetching"
    QUEUED = "queued"
    SCHEDULED = "scheduled"
    DOWNLOADING = "downloading"
    PROCESSING = "processing"
    PAUSED = "paused"
    DONE = "done"
    ERROR = "error"


class ErrorKind(StrEnum):
    """Reason a download or metadata request failed."""

    UNSUPPORTED_URL = "unsupported_url"
    EXTRACTION = "extraction"
    NETWORK = "network"
    UNKNOWN = "unknown"


class CloseAction(StrEnum):
    """What the window close button does."""

    ASK = "ask"
    QUIT = "quit"
    TRAY = "tray"


@dataclass(slots=True)
class DownloadItem:
    """One entry of the download queue.

    Attributes:
        output_base: File name without extension, decided before the first start so that a
            resumed download keeps writing to the same partial file.
        progress: Completed fraction between 0.0 and 1.0.
    """

    id: str
    url: str
    quality: Quality
    output_dir: Path
    order: int
    created_at: datetime
    status: DownloadStatus = DownloadStatus.FETCHING
    title: str | None = None
    site: str | None = None
    thumbnail_url: str | None = None
    scheduled_at: datetime | None = None
    output_base: str | None = None
    progress: float = 0.0
    speed_bps: float | None = None
    eta_s: int | None = None
    file_path: Path | None = None
    size_bytes: int | None = None
    error: ErrorKind | None = None
    error_detail: str = ""

    @property
    def is_active(self) -> bool:
        """Whether a process is currently working on this item."""
        return self.status in (DownloadStatus.DOWNLOADING, DownloadStatus.PROCESSING)

    @property
    def is_finished(self) -> bool:
        """Whether the file was downloaded completely."""
        return self.status is DownloadStatus.DONE


@dataclass(slots=True)
class Settings:
    """User preferences persisted between runs."""

    download_dir: Path
    default_quality: Quality = Quality.BEST
    parallel_enabled: bool = True
    max_parallel: int = 3
    speed_limit_kbps: int | None = None
    close_action: CloseAction = CloseAction.ASK
    tray_notice_shown: bool = False
    language: str = "en"
    start_with_windows: bool = False
    user_ytdlp_version: str | None = None


def new_item(
    url: str,
    quality: Quality,
    output_dir: Path,
    order: int,
    now: datetime,
    scheduled_at: datetime | None = None,
) -> DownloadItem:
    """Create a queue entry waiting for its metadata.

    Args:
        url: Link pasted by the user.
        quality: Requested quality.
        output_dir: Folder the file will be saved to.
        order: Position in the queue; lower starts first.
        now: Creation time.
        scheduled_at: Optional start time.

    Returns:
        A new item in the ``FETCHING`` state.
    """
    return DownloadItem(
        id=uuid.uuid4().hex,
        url=url,
        quality=quality,
        output_dir=output_dir,
        order=order,
        created_at=now,
        scheduled_at=scheduled_at,
    )
