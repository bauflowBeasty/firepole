"""Protocols the presenters depend on; implementations live in the other service modules."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from firepole.domain.models import DownloadItem, ErrorKind
from firepole.services.ytdlp_protocol import Metadata, ProgressEvent


class DownloadListener(Protocol):
    """Receives the outcome of running downloads."""

    def download_progress(self, item_id: str, event: ProgressEvent) -> None:
        """Handle a progress update."""
        ...

    def download_processing(self, item_id: str) -> None:
        """Handle the start of post-processing."""
        ...

    def download_finished(self, item_id: str, file_path: Path) -> None:
        """Handle a completed download."""
        ...

    def download_failed(self, item_id: str, kind: ErrorKind, detail: str) -> None:
        """Handle a failed download."""
        ...


class Downloader(Protocol):
    """Runs downloads in the background."""

    def set_listener(self, listener: DownloadListener) -> None:
        """Choose who receives download events."""
        ...

    def start(self, item: DownloadItem, output_base: str, rate_bps: int | None) -> None:
        """Start or resume downloading an item."""
        ...

    def stop(self, item_id: str) -> None:
        """Stop an item on purpose; no event is emitted for it."""
        ...

    def stop_all(self) -> None:
        """Stop every download and wait until their processes are gone."""
        ...

    def running_ids(self) -> set[str]:
        """Return the ids of items being downloaded."""
        ...


class MetadataListener(Protocol):
    """Receives metadata results."""

    def metadata_ready(self, item_id: str, metadata: Metadata) -> None:
        """Handle details for a link."""
        ...

    def metadata_failed(self, item_id: str, kind: ErrorKind, detail: str) -> None:
        """Handle a link whose details could not be read."""
        ...


class MetadataFetcher(Protocol):
    """Reads link details in the background."""

    def set_listener(self, listener: MetadataListener) -> None:
        """Choose who receives metadata events."""
        ...

    def fetch(self, item_id: str, url: str) -> None:
        """Start reading the details of a link."""
        ...

    def cancel(self, item_id: str) -> None:
        """Stop reading the details of a link; no event is emitted for it."""
        ...

    def cancel_all(self) -> None:
        """Stop reading the details of every link, waiting until nothing is left running."""
        ...


@dataclass(frozen=True, slots=True)
class UpdateResult:
    """Outcome of updating yt-dlp."""

    success: bool
    version: str | None
    detail: str


class ToolUpdater(Protocol):
    """Updates the download engine."""

    def update(self, on_done: Callable[[UpdateResult], None]) -> None:
        """Update yt-dlp and report the outcome."""
        ...

    def cancel(self) -> None:
        """Stop an update in progress; its outcome is not reported."""
        ...


class Clock(Protocol):
    """Source of the current time."""

    def now(self) -> datetime:
        """Return the current local time, timezone-aware."""
        ...


class Ticker(Protocol):
    """Repeating timer."""

    def start(self, interval_ms: int, callback: Callable[[], None]) -> None:
        """Call ``callback`` every ``interval_ms`` milliseconds."""
        ...


class FileRevealer(Protocol):
    """Shows files in Windows Explorer."""

    def reveal(self, path: Path) -> None:
        """Select a file in Explorer, or open its folder when the file is gone."""
        ...


class Autostart(Protocol):
    """Starts the app when Windows starts."""

    def is_supported(self) -> bool:
        """Whether autostart can be configured in this build."""
        ...

    def set_enabled(self, enabled: bool) -> None:
        """Turn autostart on or off."""
        ...
