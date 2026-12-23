"""Hand-written test doubles shared by presenter tests."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from firepole.domain.models import DownloadItem, Quality
from firepole.presenters.messages import MessageKey, MessageKind
from firepole.services.ports import DownloadListener, MetadataListener, UpdateResult


class MemoryQueueRepository:
    def __init__(self, items: list[DownloadItem] | None = None) -> None:
        self.items = list(items or [])
        self.saves = 0

    def load(self) -> list[DownloadItem]:
        return list(self.items)

    def save(self, items: Sequence[DownloadItem]) -> None:
        self.items = list(items)
        self.saves += 1


class FakeQueueView:
    def __init__(self) -> None:
        self.rendered: list[DownloadItem] = []
        self.updated: list[DownloadItem] = []
        self.removed: list[str] = []
        self.footer: tuple[bool, int, int | None, bool] | None = None
        self.defaults: tuple[Path, Quality] | None = None
        self.cleared = 0
        self.messages: list[tuple[MessageKind, MessageKey, str]] = []

    def render_items(self, items: Sequence[DownloadItem]) -> None:
        self.rendered = list(items)

    def update_item(self, item: DownloadItem) -> None:
        self.updated.append(item)

    def remove_item(self, item_id: str) -> None:
        self.removed.append(item_id)

    def set_footer(
        self,
        parallel_enabled: bool,
        max_parallel: int,
        speed_limit_kbps: int | None,
        all_paused: bool,
    ) -> None:
        self.footer = (parallel_enabled, max_parallel, speed_limit_kbps, all_paused)

    def set_defaults(self, folder: Path, quality: Quality) -> None:
        self.defaults = (folder, quality)

    def clear_url_input(self) -> None:
        self.cleared += 1

    def show_message(self, kind: MessageKind, key: MessageKey, detail: str = "") -> None:
        self.messages.append((kind, key, detail))


@dataclass
class Started:
    item_id: str
    output_base: str
    rate_bps: int | None


class FakeDownloader:
    def __init__(self) -> None:
        self.listener: DownloadListener | None = None
        self.started: list[Started] = []
        self.stopped: list[str] = []
        self.running: set[str] = set()
        self.stop_all_calls = 0

    def set_listener(self, listener: DownloadListener) -> None:
        self.listener = listener

    def start(self, item: DownloadItem, output_base: str, rate_bps: int | None) -> None:
        self.started.append(Started(item.id, output_base, rate_bps))
        self.running.add(item.id)

    def stop(self, item_id: str) -> None:
        self.stopped.append(item_id)
        self.running.discard(item_id)

    def stop_all(self) -> None:
        self.stop_all_calls += 1
        self.running.clear()

    def running_ids(self) -> set[str]:
        return set(self.running)

    def finish(self, item_id: str, path: Path) -> None:
        self.running.discard(item_id)
        assert self.listener is not None
        self.listener.download_finished(item_id, path)


class FakeMetadataFetcher:
    def __init__(self) -> None:
        self.listener: MetadataListener | None = None
        self.fetched: list[tuple[str, str]] = []
        self.cancelled: list[str] = []
        self.cancel_all_calls = 0

    def set_listener(self, listener: MetadataListener) -> None:
        self.listener = listener

    def fetch(self, item_id: str, url: str) -> None:
        self.fetched.append((item_id, url))

    def cancel(self, item_id: str) -> None:
        self.cancelled.append(item_id)

    def cancel_all(self) -> None:
        self.cancel_all_calls += 1


class FakeClock:
    def __init__(self, now: datetime) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current


class FakeTicker:
    def __init__(self) -> None:
        self.interval: int | None = None
        self.callback: Callable[[], None] | None = None

    def start(self, interval_ms: int, callback: Callable[[], None]) -> None:
        self.interval = interval_ms
        self.callback = callback


class FakeRevealer:
    def __init__(self) -> None:
        self.revealed: list[Path] = []

    def reveal(self, path: Path) -> None:
        self.revealed.append(path)


class FakeNotifier:
    def __init__(self) -> None:
        self.finished: list[str] = []

    def download_finished(self, title: str) -> None:
        self.finished.append(title)


@dataclass
class FakeFiles:
    names: dict[Path, list[str]] = field(default_factory=dict)
    deleted: list[tuple[Path, str]] = field(default_factory=list)
    ensured: list[Path] = field(default_factory=list)
    fail_folders: set[Path] = field(default_factory=set)

    def existing_names(self, folder: Path) -> list[str]:
        return self.names.get(folder, [])

    def delete_partials(self, folder: Path, base: str) -> int:
        self.deleted.append((folder, base))
        return 1

    def ensure_folder(self, folder: Path) -> None:
        if folder in self.fail_folders:
            raise OSError("denied")
        self.ensured.append(folder)


class FakeUpdater:
    def __init__(self) -> None:
        self.pending: Callable[[UpdateResult], None] | None = None

    def update(self, on_done: Callable[[UpdateResult], None]) -> None:
        self.pending = on_done

    def cancel(self) -> None:
        self.pending = None


class FakeAutostart:
    def __init__(self, supported: bool = True, fail: bool = False) -> None:
        self.supported = supported
        self.fail = fail
        self.enabled: list[bool] = []

    def is_supported(self) -> bool:
        return self.supported

    def set_enabled(self, enabled: bool) -> None:
        if self.fail:
            raise OSError("registry denied")
        self.enabled.append(enabled)
