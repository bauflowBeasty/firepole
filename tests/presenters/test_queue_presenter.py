from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from firepole.domain.models import DownloadItem, DownloadStatus, ErrorKind, Quality, new_item
from firepole.domain.naming import max_title_length
from firepole.presenters.messages import MessageKey, MessageKind
from firepole.presenters.queue_presenter import FileOps, QueuePresenter
from firepole.services.repositories import JsonFile
from firepole.services.settings_store import SettingsStore
from firepole.services.ytdlp_protocol import Metadata, ProgressEvent
from tests.fakes.fakes import (
    FakeClock,
    FakeDownloader,
    FakeFiles,
    FakeMetadataFetcher,
    FakeNotifier,
    FakeQueueView,
    FakeRevealer,
    FakeTicker,
    MemoryQueueRepository,
)

NOW = datetime(2026, 12, 4, 20, 0, tzinfo=UTC)
META = Metadata("My Song", "Youtube", None)


@dataclass
class Env:
    presenter: QueuePresenter
    view: FakeQueueView
    repo: MemoryQueueRepository
    settings: SettingsStore
    downloader: FakeDownloader
    metadata: FakeMetadataFetcher
    clock: FakeClock
    ticker: FakeTicker
    revealer: FakeRevealer
    notifier: FakeNotifier
    files: FakeFiles
    folder: Path

    def item(self, index: int = -1) -> DownloadItem:
        return self.repo.items[index]

    def add_ready(self, url: str, scheduled_at: datetime | None = None) -> DownloadItem:
        self.presenter.add(url, None, None, scheduled_at)
        item = self.repo.items[-1]
        self.presenter.metadata_ready(item.id, META)
        return item


@pytest.fixture
def make_env(tmp_path: Path):  # type: ignore[no-untyped-def]
    def build(items: list[DownloadItem] | None = None, **settings: object) -> Env:
        folder = tmp_path / "Videos"
        store = SettingsStore(JsonFile(tmp_path / "settings.json"), folder)
        if settings:
            store.update(**settings)
        env = Env(
            presenter=None,  # type: ignore[arg-type]
            view=FakeQueueView(),
            repo=MemoryQueueRepository(items),
            settings=store,
            downloader=FakeDownloader(),
            metadata=FakeMetadataFetcher(),
            clock=FakeClock(NOW),
            ticker=FakeTicker(),
            revealer=FakeRevealer(),
            notifier=FakeNotifier(),
            files=FakeFiles(),
            folder=folder,
        )
        env.presenter = QueuePresenter(
            env.view,
            env.repo,
            store,
            env.downloader,
            env.metadata,
            env.clock,
            env.ticker,
            env.revealer,
            env.notifier,
            FileOps(env.files.existing_names, env.files.delete_partials, env.files.ensure_folder),
        )
        store.subscribe(env.presenter)
        env.presenter.start()
        return env

    return build


@pytest.mark.parametrize("url", ["", "   ", "hola", "ftp://x.test/v"])
def test_add_invalid_url_shows_message(make_env, url: str) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    env.presenter.add(url, None, None, None)
    assert env.repo.items == []
    assert env.view.messages == [(MessageKind.WARNING, MessageKey.INVALID_URL, "")]


def test_add_duplicate_active_url_rejected(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    env.presenter.add("https://x.test/v", None, None, None)
    env.presenter.add(" https://x.test/v ", None, None, None)
    assert len(env.repo.items) == 1
    assert env.view.messages[-1][1] is MessageKey.ALREADY_IN_QUEUE


def test_add_duplicate_of_done_allowed(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    first = env.add_ready("https://x.test/v")
    env.downloader.finish(first.id, env.folder / "My Song.mp4")
    env.presenter.add("https://x.test/v", None, None, None)
    assert len(env.repo.items) == 2


def test_add_uses_defaults_and_fetches_metadata(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env(default_quality=Quality.AUDIO_MP3)
    env.presenter.add("https://x.test/v", None, None, None)
    item = env.item()
    assert item.quality is Quality.AUDIO_MP3
    assert item.output_dir == env.folder
    assert item.status is DownloadStatus.FETCHING
    assert env.metadata.fetched == [(item.id, "https://x.test/v")]
    assert env.view.cleared == 1


def test_add_with_custom_folder_and_quality(make_env, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    env.presenter.add("https://x.test/v", Quality.P720, tmp_path / "other", None)
    assert env.item().quality is Quality.P720
    assert env.item().output_dir == tmp_path / "other"


def test_metadata_ready_starts_download_when_free(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    env.files.names[env.folder] = ["My Song.mp4"]
    item = env.add_ready("https://x.test/v")
    assert item.title == "My Song" and item.site == "Youtube"
    assert item.status is DownloadStatus.DOWNLOADING
    assert env.downloader.started[0].output_base == "My Song (2)"
    assert env.files.ensured == [env.folder]


def test_metadata_ready_future_schedule_waits(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    item = env.add_ready("https://x.test/v", NOW + timedelta(hours=3))
    assert item.status is DownloadStatus.SCHEDULED
    assert env.downloader.started == []


def test_metadata_failed_sets_error(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    env.presenter.add("https://x.test/v", None, None, None)
    env.presenter.metadata_failed(env.item().id, ErrorKind.UNSUPPORTED_URL, "Unsupported URL")
    assert env.item().status is DownloadStatus.ERROR
    assert env.item().error is ErrorKind.UNSUPPORTED_URL


def test_sequential_mode_starts_one(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env(parallel_enabled=False)
    items = [env.add_ready(f"https://x.test/{n}") for n in range(3)]
    assert [s.item_id for s in env.downloader.started] == [items[0].id]
    env.downloader.finish(items[0].id, env.folder / "a.mp4")
    assert [s.item_id for s in env.downloader.started] == [items[0].id, items[1].id]


def test_parallel_respects_max(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env(max_parallel=2)
    for n in range(4):
        env.add_ready(f"https://x.test/{n}")
    assert len(env.downloader.started) == 2


def test_tick_starts_due_scheduled_item_first(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env(parallel_enabled=False)
    running = env.add_ready("https://x.test/running")
    waiting = env.add_ready("https://x.test/waiting")
    scheduled = env.add_ready("https://x.test/later", NOW + timedelta(minutes=5))
    assert env.ticker.interval == 15000
    env.clock.current = NOW + timedelta(minutes=5)
    assert env.ticker.callback is not None
    env.ticker.callback()
    assert scheduled.status is DownloadStatus.QUEUED
    env.downloader.finish(running.id, env.folder / "a.mp4")
    assert env.downloader.started[-1].item_id == scheduled.id
    assert waiting.status is DownloadStatus.QUEUED


def test_pause_and_resume_keep_output_base(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    item = env.add_ready("https://x.test/v")
    env.presenter.pause(item.id)
    assert item.status is DownloadStatus.PAUSED
    assert env.downloader.stopped == [item.id]
    env.files.names[env.folder] = ["My Song.mp4.part"]
    env.presenter.resume(item.id)
    assert item.status is DownloadStatus.DOWNLOADING
    assert [s.output_base for s in env.downloader.started] == ["My Song", "My Song"]


def test_progress_updates_view_without_saving(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    item = env.add_ready("https://x.test/v")
    saves = env.repo.saves
    env.presenter.download_progress(item.id, ProgressEvent(50, 100, 10.0, 5))
    assert item.progress == 0.5 and item.speed_bps == 10.0 and item.eta_s == 5
    assert env.view.updated[-1] is item
    assert env.repo.saves == saves


def test_processing_sets_status(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    item = env.add_ready("https://x.test/v")
    env.presenter.download_processing(item.id)
    assert item.status is DownloadStatus.PROCESSING


def test_remove_partial_deletes_partials(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    item = env.add_ready("https://x.test/v")
    env.presenter.remove(item.id)
    assert env.downloader.stopped == [item.id]
    assert env.files.deleted == [(env.folder, "My Song")]
    assert env.repo.items == []
    assert env.view.removed == [item.id]


def test_remove_fetching_cancels_metadata(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    env.presenter.add("https://x.test/v", None, None, None)
    item_id = env.item().id
    env.presenter.remove(item_id)
    assert env.metadata.cancelled == [item_id]
    assert env.files.deleted == []


def test_remove_done_never_deletes(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    item = env.add_ready("https://x.test/v")
    env.downloader.finish(item.id, env.folder / "My Song.mp4")
    env.presenter.remove(item.id)
    assert env.files.deleted == []
    assert env.repo.items == []


def test_finished_sets_done_and_notifies(make_env, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    item = env.add_ready("https://x.test/v")
    path = tmp_path / "My Song.mp4"
    path.write_bytes(b"12345")
    env.downloader.finish(item.id, path)
    assert item.status is DownloadStatus.DONE
    assert item.progress == 1.0 and item.file_path == path and item.size_bytes == 5
    assert env.notifier.finished == ["My Song"]
    env.presenter.reveal(item.id)
    assert env.revealer.revealed == [path]


def test_failed_download_sets_error_and_continues_queue(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env(parallel_enabled=False)
    first = env.add_ready("https://x.test/1")
    second = env.add_ready("https://x.test/2")
    env.downloader.running.discard(first.id)
    env.presenter.download_failed(first.id, ErrorKind.NETWORK, "timed out")
    assert first.status is DownloadStatus.ERROR and first.error is ErrorKind.NETWORK
    assert env.view.messages[-1] == (MessageKind.ERROR, MessageKey.DOWNLOAD_FAILED, "My Song")
    assert second.status is DownloadStatus.DOWNLOADING


def test_resume_error_clears_it(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    item = env.add_ready("https://x.test/1")
    env.downloader.running.discard(item.id)
    env.presenter.download_failed(item.id, ErrorKind.NETWORK, "timed out")
    env.presenter.resume(item.id)
    assert item.error is None and item.status is DownloadStatus.DOWNLOADING


def test_speed_limit_restarts_active_with_new_rate(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    first = env.add_ready("https://x.test/1")
    second = env.add_ready("https://x.test/2")
    env.presenter.set_speed_limit(1000)
    assert env.settings.get().speed_limit_kbps == 1000
    assert set(env.downloader.stopped) == {first.id, second.id}
    assert [s.rate_bps for s in env.downloader.started[-2:]] == [512000, 512000]
    assert env.view.footer == (True, 3, 1000, False)


def test_set_parallel_updates_settings_and_schedules(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env(parallel_enabled=False)
    for n in range(3):
        env.add_ready(f"https://x.test/{n}")
    env.presenter.set_parallel(True, 2)
    assert env.settings.get().parallel_enabled and env.settings.get().max_parallel == 2
    assert len(env.downloader.started) == 2


def test_pause_all_and_resume_all(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env(max_parallel=1)
    first = env.add_ready("https://x.test/1")
    second = env.add_ready("https://x.test/2")
    env.presenter.pause_all()
    assert first.status is DownloadStatus.PAUSED and second.status is DownloadStatus.PAUSED
    assert env.presenter.all_paused()
    assert not env.presenter.any_active()
    env.presenter.resume_all()
    assert first.status is DownloadStatus.DOWNLOADING
    assert second.status is DownloadStatus.QUEUED


def test_start_now_moves_scheduled_to_front(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    item = env.add_ready("https://x.test/v", NOW + timedelta(hours=1))
    env.presenter.start_now(item.id)
    assert item.scheduled_at is None
    assert item.status is DownloadStatus.DOWNLOADING


def test_clear_finished_keeps_files(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    done = env.add_ready("https://x.test/1")
    env.downloader.finish(done.id, env.folder / "a.mp4")
    active = env.add_ready("https://x.test/2")
    env.presenter.clear_finished()
    assert env.repo.items == [active]
    assert env.files.deleted == []
    assert env.view.removed == [done.id]


def test_shutdown_stops_all_and_requeues(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    item = env.add_ready("https://x.test/v")
    env.presenter.shutdown()
    assert env.downloader.stop_all_calls == 1
    assert env.repo.items[0].status is DownloadStatus.QUEUED
    assert item.output_base == "My Song"


def test_start_resumes_after_restart(make_env) -> None:  # type: ignore[no-untyped-def]
    stored = new_item("https://x.test/v", Quality.BEST, Path("C:/v"), 0, NOW)
    stored.status = DownloadStatus.DOWNLOADING
    stored.title = "Old"
    stored.output_base = "Old"
    stored.progress = 0.3
    fetching = new_item("https://x.test/f", Quality.BEST, Path("C:/v"), 1, NOW)
    env = make_env([stored, fetching])
    assert env.downloader.started[0].item_id == stored.id
    assert env.downloader.started[0].output_base == "Old"
    assert env.metadata.fetched == [(fetching.id, "https://x.test/f")]
    assert env.view.rendered == [stored, fetching]


def test_overdue_schedule_starts_on_launch(make_env) -> None:  # type: ignore[no-untyped-def]
    stored = new_item("https://x.test/v", Quality.BEST, Path("C:/v"), 0, NOW)
    stored.status = DownloadStatus.SCHEDULED
    stored.scheduled_at = NOW - timedelta(hours=2)
    stored.title = "Old"
    make_env([stored])
    assert stored.status is DownloadStatus.DOWNLOADING


def test_folder_unavailable_sets_error(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    env.files.fail_folders.add(env.folder)
    item = env.add_ready("https://x.test/v")
    assert item.status is DownloadStatus.ERROR
    assert env.view.messages[-1][1] is MessageKey.FOLDER_UNAVAILABLE
    assert env.downloader.started == []


def test_settings_change_updates_defaults(make_env, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    env.settings.update(download_dir=tmp_path / "new", default_quality=Quality.P480)
    assert env.view.defaults == (tmp_path / "new", Quality.P480)


def test_parallel_items_with_same_title_get_different_names(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    first = env.add_ready("https://x.test/1")
    second = env.add_ready("https://x.test/2")
    assert first.output_base == "My Song"
    assert second.output_base == "My Song (2)"


def test_speed_limit_never_restarts_processing(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env(speed_limit_kbps=1000)
    first = env.add_ready("https://x.test/1")
    env.presenter.download_processing(first.id)
    env.add_ready("https://x.test/2")
    assert first.id not in env.downloader.stopped
    assert first.status is DownloadStatus.PROCESSING
    assert env.downloader.started[-1].rate_bps == 1024000


def test_speed_limit_share_grows_when_a_download_finishes(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env(speed_limit_kbps=1000)
    first = env.add_ready("https://x.test/1")
    second = env.add_ready("https://x.test/2")
    env.downloader.finish(first.id, env.folder / "a.mp4")
    assert second.status is DownloadStatus.DOWNLOADING
    assert env.downloader.started[-1].item_id == second.id
    assert env.downloader.started[-1].rate_bps == 1024000


def test_changing_speed_limit_restarts_each_download_once(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    first = env.add_ready("https://x.test/1")
    env.presenter.set_speed_limit(1000)
    assert env.downloader.stopped == [first.id]


def test_pause_all_holds_links_still_reading_details(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    env.presenter.add("https://x.test/v", None, None, None)
    item = env.item()
    env.presenter.pause_all()
    env.presenter.metadata_ready(item.id, META)
    assert item.status is DownloadStatus.PAUSED
    assert item.title == "My Song"
    assert env.downloader.started == []
    env.presenter.resume_all()
    assert item.status is DownloadStatus.DOWNLOADING


def test_shutdown_cancels_detail_reading_and_runs_once(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    env.presenter.add("https://x.test/v", None, None, None)
    env.presenter.shutdown()
    env.presenter.shutdown()
    assert env.metadata.cancel_all_calls == 1
    assert env.downloader.stop_all_calls == 1


def test_add_several_links_at_once(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    env.presenter.add("https://x.test/1 https://x.test/2\nhttps://x.test/3", None, None, None)
    assert [i.url for i in env.repo.items] == [
        "https://x.test/1",
        "https://x.test/2",
        "https://x.test/3",
    ]
    assert env.view.messages == []


def test_add_same_youtube_video_with_another_link_is_rejected(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    env.presenter.add("https://youtu.be/abc?si=1", None, None, None)
    env.presenter.add("https://www.youtube.com/watch?v=abc", None, None, None)
    assert len(env.repo.items) == 1
    assert env.view.messages[-1][1] is MessageKey.ALREADY_IN_QUEUE


def test_start_now_starts_waiting_item_even_when_slots_are_full(make_env) -> None:  # type: ignore[no-untyped-def]
    env = make_env(parallel_enabled=False)
    first = env.add_ready("https://x.test/1")
    second = env.add_ready("https://x.test/2")
    assert second.status is DownloadStatus.QUEUED
    env.presenter.start_now(second.id)
    assert second.status is DownloadStatus.DOWNLOADING
    assert first.status is DownloadStatus.DOWNLOADING


def test_long_folder_keeps_paths_within_windows_limit(make_env, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    env = make_env()
    folder = Path("C:/" + "x" * 150)
    env.presenter.add("https://x.test/v", None, folder, None)
    env.presenter.metadata_ready(env.item().id, Metadata("t" * 300, "Youtube", None))
    base = env.item().output_base
    assert base is not None
    assert len(base) == max_title_length(folder) < 150
