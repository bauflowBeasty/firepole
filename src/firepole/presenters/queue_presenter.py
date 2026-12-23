"""Behaviour of the download queue."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from firepole.domain.models import (
    DownloadItem,
    DownloadStatus,
    ErrorKind,
    Quality,
    Settings,
    new_item,
)
from firepole.domain.naming import max_title_length, sanitize_title, unique_base
from firepole.domain.queue_rules import (
    next_order,
    next_to_start,
    normalize_after_restart,
    per_download_rate_bps,
    promote_due,
)
from firepole.domain.urls import canonical_url, split_links
from firepole.presenters.messages import MessageKey, MessageKind
from firepole.services.ports import Clock, Downloader, FileRevealer, MetadataFetcher, Ticker
from firepole.services.repositories import QueueRepository
from firepole.services.settings_store import SettingsStore
from firepole.services.ytdlp_protocol import Metadata, ProgressEvent

TICK_INTERVAL_MS = 15000
_URL_PREFIXES = ("http://", "https://")


class QueueView(Protocol):
    """What the queue screens can display."""

    def render_items(self, items: Sequence[DownloadItem]) -> None:
        """Show the whole queue."""
        ...

    def update_item(self, item: DownloadItem) -> None:
        """Show the new state of one item, adding it if new."""
        ...

    def remove_item(self, item_id: str) -> None:
        """Stop showing an item."""
        ...

    def set_footer(
        self,
        parallel_enabled: bool,
        max_parallel: int,
        speed_limit_kbps: int | None,
        all_paused: bool,
    ) -> None:
        """Show the queue-wide controls."""
        ...

    def set_defaults(self, folder: Path, quality: Quality) -> None:
        """Show the default folder and quality for new links."""
        ...

    def clear_url_input(self) -> None:
        """Empty the link field."""
        ...

    def show_message(self, kind: MessageKind, key: MessageKey, detail: str = "") -> None:
        """Show a short notification."""
        ...


class Notifier(Protocol):
    """Tells the user about finished downloads while the window is hidden."""

    def download_finished(self, title: str) -> None:
        """Announce a finished download."""
        ...


@dataclass(frozen=True, slots=True)
class FileOps:
    """File system operations the presenter needs, injected for testing."""

    existing_names: Callable[[Path], list[str]]
    delete_partials: Callable[[Path, str], int]
    ensure_folder: Callable[[Path], None]


class QueuePresenter:
    """Decides what the queue does in response to the user, the downloader and the clock."""

    def __init__(
        self,
        view: QueueView,
        repository: QueueRepository,
        settings: SettingsStore,
        downloader: Downloader,
        metadata: MetadataFetcher,
        clock: Clock,
        ticker: Ticker,
        revealer: FileRevealer,
        notifier: Notifier,
        files: FileOps,
    ) -> None:
        """Create the presenter and register it as the services' listener.

        Args:
            view: Queue screens.
            repository: Queue storage.
            settings: User settings.
            downloader: Runs downloads.
            metadata: Reads link details.
            clock: Current time.
            ticker: Timer for scheduled downloads.
            revealer: Shows files in Explorer.
            notifier: Announces finished downloads.
            files: File system operations.
        """
        self._view = view
        self._repository = repository
        self._settings = settings
        self._downloader = downloader
        self._metadata = metadata
        self._clock = clock
        self._ticker = ticker
        self._revealer = revealer
        self._notifier = notifier
        self._files = files
        self._items: list[DownloadItem] = []
        self._rates: dict[str, int | None] = {}
        self._held: set[str] = set()
        self._forced: set[str] = set()
        self._shut_down = False
        downloader.set_listener(self)
        metadata.set_listener(self)

    def start(self) -> None:
        """Load the stored queue, resume interrupted work and start the timer."""
        self._items = self._repository.load()
        normalize_after_restart(self._items)
        promote_due(self._items, self._clock.now())
        self._view.render_items(list(self._items))
        settings = self._settings.get()
        self._view.set_defaults(settings.download_dir, settings.default_quality)
        for item in self._items:
            if item.status is DownloadStatus.FETCHING:
                self._metadata.fetch(item.id, item.url)
        self._ticker.start(TICK_INTERVAL_MS, self.tick)
        self._schedule()
        self._save()

    def add(
        self,
        url: str,
        quality: Quality | None,
        folder: Path | None,
        scheduled_at: datetime | None,
    ) -> None:
        """Add a link to the queue.

        Args:
            url: Link pasted by the user.
            quality: Requested quality, or ``None`` for the default.
            folder: Target folder, or ``None`` for the default.
            scheduled_at: Optional start time.
        """
        links = split_links(url)
        if not links:
            self._view.show_message(MessageKind.WARNING, MessageKey.INVALID_URL)
            return
        for link in links:
            self._add_one(link, quality, folder, scheduled_at)

    def _add_one(
        self,
        url: str,
        quality: Quality | None,
        folder: Path | None,
        scheduled_at: datetime | None,
    ) -> None:
        if not url.lower().startswith(_URL_PREFIXES) or len(url) <= len("https://"):
            self._view.show_message(MessageKind.WARNING, MessageKey.INVALID_URL)
            return
        key = canonical_url(url)
        if any(canonical_url(i.url) == key and not i.is_finished for i in self._items):
            self._view.show_message(MessageKind.INFO, MessageKey.ALREADY_IN_QUEUE)
            return
        settings = self._settings.get()
        item = new_item(
            url,
            quality or settings.default_quality,
            folder or settings.download_dir,
            next_order(self._items),
            self._clock.now(),
            scheduled_at,
        )
        self._items.append(item)
        self._view.clear_url_input()
        self._changed(item)
        self._metadata.fetch(item.id, url)

    def pause(self, item_id: str) -> None:
        """Pause one item.

        Args:
            item_id: Item to pause.
        """
        item = self._find(item_id)
        if item is None or item.status not in _PAUSABLE:
            return
        if item.is_active:
            self._downloader.stop(item.id)
        item.status = DownloadStatus.PAUSED
        item.speed_bps = None
        item.eta_s = None
        self._changed(item)
        self._schedule()

    def resume(self, item_id: str) -> None:
        """Resume a paused or failed item.

        Args:
            item_id: Item to resume.
        """
        item = self._find(item_id)
        if item is None or item.status not in (DownloadStatus.PAUSED, DownloadStatus.ERROR):
            return
        if item.status is DownloadStatus.ERROR and item.title is None:
            item.status = DownloadStatus.FETCHING
            self._metadata.fetch(item.id, item.url)
        else:
            item.status = DownloadStatus.QUEUED
        item.error = None
        item.error_detail = ""
        self._changed(item)
        self._schedule()

    def remove(self, item_id: str) -> None:
        """Remove an item; unfinished items also lose their partial files.

        Args:
            item_id: Item to remove.
        """
        item = self._find(item_id)
        if item is None:
            return
        if item.is_active:
            self._downloader.stop(item.id)
        if item.status is DownloadStatus.FETCHING:
            self._metadata.cancel(item.id)
        if not item.is_finished and item.output_base:
            self._files.delete_partials(item.output_dir, item.output_base)
        self._items.remove(item)
        self._view.remove_item(item.id)
        self._save()
        self._schedule()

    def start_now(self, item_id: str) -> None:
        """Move a waiting or scheduled item to the front of the queue.

        Args:
            item_id: Item to start.
        """
        item = self._find(item_id)
        if item is None or item.status not in (DownloadStatus.QUEUED, DownloadStatus.SCHEDULED):
            return
        item.scheduled_at = None
        item.order = min(i.order for i in self._items) - 1
        item.status = DownloadStatus.QUEUED
        self._changed(item)
        self._schedule()
        if item.status is DownloadStatus.QUEUED:
            # Every slot is busy: the user asked for this one now, so it runs as an extra.
            self._forced.add(item.id)
            self._schedule()

    def reveal(self, item_id: str) -> None:
        """Show an item's file, or its folder, in Explorer.

        Args:
            item_id: Item to reveal.
        """
        item = self._find(item_id)
        if item is not None:
            self._revealer.reveal(item.file_path or item.output_dir)

    def pause_all(self) -> None:
        """Pause every running and waiting item."""
        for item in self._items:
            if item.status is DownloadStatus.FETCHING:
                self._held.add(item.id)
            elif item.status in _PAUSABLE:
                if item.is_active:
                    self._downloader.stop(item.id)
                item.status = DownloadStatus.PAUSED
                item.speed_bps = None
                item.eta_s = None
                self._view.update_item(item)
        self._save()

    def resume_all(self) -> None:
        """Resume every paused item."""
        self._held.clear()
        for item in self._items:
            if item.status is DownloadStatus.PAUSED:
                item.status = DownloadStatus.QUEUED
                self._view.update_item(item)
        self._schedule()
        self._save()

    def set_parallel(self, enabled: bool, max_parallel: int) -> None:
        """Change how many downloads may run at once.

        Args:
            enabled: Whether several downloads may run at once.
            max_parallel: Maximum simultaneous downloads.
        """
        self._settings.update(parallel_enabled=enabled, max_parallel=max(1, min(10, max_parallel)))

    def set_speed_limit(self, kbps: int | None) -> None:
        """Change the total speed limit and apply it to running downloads.

        Args:
            kbps: Limit in KB/s, or ``None`` for no limit.
        """
        self._settings.update(speed_limit_kbps=kbps)

    def clear_finished(self) -> None:
        """Remove finished items from the list without touching their files."""
        for item in [i for i in self._items if i.is_finished]:
            self._items.remove(item)
            self._view.remove_item(item.id)
        self._save()

    def tick(self) -> None:
        """Start scheduled items whose time has come."""
        for item in promote_due(self._items, self._clock.now()):
            self._changed(item)
        self._schedule()

    def shutdown(self) -> None:
        """Stop every process and store the queue so it resumes next time; runs only once."""
        if self._shut_down:
            return
        self._shut_down = True
        self._metadata.cancel_all()
        self._downloader.stop_all()
        normalize_after_restart(self._items)
        self._save()

    def any_active(self) -> bool:
        """Whether any download is running."""
        return any(i.is_active for i in self._items)

    def all_paused(self) -> bool:
        """Whether something is paused and nothing is running or waiting."""
        has_paused = any(i.status is DownloadStatus.PAUSED for i in self._items)
        return has_paused and not any(i.status in _PAUSABLE for i in self._items)

    def metadata_ready(self, item_id: str, metadata: Metadata) -> None:
        """Store a link's details and queue it.

        Args:
            item_id: Item the details belong to.
            metadata: Title, site and thumbnail.
        """
        item = self._find(item_id)
        if item is None or item.status is not DownloadStatus.FETCHING:
            return
        item.title = metadata.title
        item.site = metadata.site
        item.thumbnail_url = metadata.thumbnail_url
        future = item.scheduled_at is not None and item.scheduled_at > self._clock.now()
        if future:
            item.status = DownloadStatus.SCHEDULED
        else:
            item.scheduled_at = None
            held = item.id in self._held
            item.status = DownloadStatus.PAUSED if held else DownloadStatus.QUEUED
        self._held.discard(item.id)
        self._changed(item)
        self._schedule()

    def metadata_failed(self, item_id: str, kind: ErrorKind, detail: str) -> None:
        """Mark a link whose details could not be read.

        Args:
            item_id: Item that failed.
            kind: Reason.
            detail: Technical output.
        """
        item = self._find(item_id)
        if item is None or item.status is not DownloadStatus.FETCHING:
            return
        self._fail(item, kind, detail)

    def download_progress(self, item_id: str, event: ProgressEvent) -> None:
        """Show progress of a running download.

        Args:
            item_id: Item that progressed.
            event: Progress data.
        """
        item = self._find(item_id)
        if item is None or not item.is_active:
            return
        if event.fraction is not None:
            item.progress = event.fraction
        item.speed_bps = event.speed_bps
        item.eta_s = event.eta_s
        self._view.update_item(item)

    def download_processing(self, item_id: str) -> None:
        """Show that a download is being merged or converted.

        Args:
            item_id: Item being processed.
        """
        item = self._find(item_id)
        if item is None or not item.is_active:
            return
        item.status = DownloadStatus.PROCESSING
        item.speed_bps = None
        item.eta_s = None
        self._changed(item)

    def download_finished(self, item_id: str, file_path: Path) -> None:
        """Mark a download as complete.

        Args:
            item_id: Item that finished.
            file_path: Final location of the file.
        """
        item = self._find(item_id)
        if item is None:
            return
        item.status = DownloadStatus.DONE
        item.progress = 1.0
        item.speed_bps = None
        item.eta_s = None
        item.file_path = file_path
        try:
            item.size_bytes = file_path.stat().st_size
        except OSError:
            item.size_bytes = None
        self._changed(item)
        self._notifier.download_finished(item.title or file_path.name)
        self._schedule()

    def download_failed(self, item_id: str, kind: ErrorKind, detail: str) -> None:
        """Mark a download as failed and continue with the queue.

        Args:
            item_id: Item that failed.
            kind: Reason.
            detail: Technical output.
        """
        item = self._find(item_id)
        if item is None or not item.is_active:
            return
        self._fail(item, kind, detail)
        self._view.show_message(MessageKind.ERROR, MessageKey.DOWNLOAD_FAILED, item.title or "")
        self._schedule()

    def settings_changed(self, settings: Settings) -> None:
        """Reflect new settings and use any newly allowed download slots.

        Args:
            settings: The new settings.
        """
        self._view.set_defaults(settings.download_dir, settings.default_quality)
        self._refresh_footer()
        self._schedule()

    def _schedule(self) -> None:
        settings = self._settings.get()
        promote_due(self._items, self._clock.now())
        if self._shut_down:
            return
        to_start = self._pick(settings)
        downloading = [i for i in self._items if i.status is DownloadStatus.DOWNLOADING]
        share = per_download_rate_bps(settings.speed_limit_kbps, len(downloading) + len(to_start))
        stale = [i for i in downloading if self._rates.get(i.id) != share]
        if not to_start and not stale:
            return
        if stale:
            # yt-dlp cannot change its rate while running; restart so the limit is shared evenly.
            for item in downloading:
                self._downloader.stop(item.id)
                item.status = DownloadStatus.QUEUED
            to_start = self._pick(settings)
        still_downloading = sum(1 for i in self._items if i.status is DownloadStatus.DOWNLOADING)
        rate = per_download_rate_bps(settings.speed_limit_kbps, still_downloading + len(to_start))
        for item in to_start:
            self._launch(item, rate)
        self._save()

    def _pick(self, settings: Settings) -> list[DownloadItem]:
        picked = next_to_start(self._items, settings.parallel_enabled, settings.max_parallel)
        forced = [
            i
            for i in self._items
            if i.id in self._forced and i.status is DownloadStatus.QUEUED and i not in picked
        ]
        return forced + picked

    def _launch(self, item: DownloadItem, rate: int | None) -> None:
        self._forced.discard(item.id)
        try:
            self._files.ensure_folder(item.output_dir)
        except OSError as error:
            self._fail(item, ErrorKind.UNKNOWN, str(error))
            self._view.show_message(
                MessageKind.ERROR, MessageKey.FOLDER_UNAVAILABLE, str(item.output_dir)
            )
            return
        if item.output_base is None:
            # Files of other items may not exist yet while yt-dlp is still starting.
            names = self._files.existing_names(item.output_dir) + [
                f"{other.output_base}."
                for other in self._items
                if other.output_base and other.output_dir == item.output_dir
            ]
            title = sanitize_title(item.title, max_length=max_title_length(item.output_dir))
            item.output_base = unique_base(title, names)
        item.status = DownloadStatus.DOWNLOADING
        self._rates[item.id] = rate
        self._downloader.start(item, item.output_base, rate)
        self._view.update_item(item)

    def _fail(self, item: DownloadItem, kind: ErrorKind, detail: str) -> None:
        item.status = DownloadStatus.ERROR
        item.error = kind
        item.error_detail = detail
        item.speed_bps = None
        item.eta_s = None
        self._changed(item)

    def _find(self, item_id: str) -> DownloadItem | None:
        return next((i for i in self._items if i.id == item_id), None)

    def _changed(self, item: DownloadItem) -> None:
        self._view.update_item(item)
        self._save()

    def _save(self) -> None:
        self._repository.save(self._items)
        self._refresh_footer()

    def _refresh_footer(self) -> None:
        s = self._settings.get()
        self._view.set_footer(
            s.parallel_enabled, s.max_parallel, s.speed_limit_kbps, self.all_paused()
        )


_PAUSABLE = (
    DownloadStatus.QUEUED,
    DownloadStatus.DOWNLOADING,
    DownloadStatus.PROCESSING,
)
