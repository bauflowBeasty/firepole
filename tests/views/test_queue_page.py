from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot

from firepole.domain.models import DownloadItem, DownloadStatus, Quality, new_item
from firepole.views.queue_page import QueuePage, QueueViewGroup, create_queue_pages

NOW = datetime(2026, 12, 4, tzinfo=UTC)


class RecordingActions:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    def __getattr__(self, name: str) -> Any:
        def record(*args: Any) -> None:
            self.calls.append((name, args))

        return record


def make_item(status: DownloadStatus, progress: float = 0.0, title: str = "Song") -> DownloadItem:
    item = new_item(f"https://x.test/{title}", Quality.BEST, Path("C:/v"), 0, NOW)
    item.status = status
    item.progress = progress
    item.title = title
    item.site = "Youtube"
    return item


@pytest.fixture
def setup(qtbot: QtBot) -> tuple[QueueViewGroup, list[QueuePage], RecordingActions]:
    host = QWidget()
    qtbot.addWidget(host)
    group, pages = create_queue_pages(host)
    for page in pages:
        qtbot.addWidget(page)
    actions = RecordingActions()
    group.set_actions(actions)
    group.set_defaults(Path("C:/Videos/Firepole"), Quality.BEST)
    group.set_footer(True, 3, None, False)
    return group, pages, actions


def test_download_button_calls_add_with_selection(setup, qtbot: QtBot) -> None:  # type: ignore[no-untyped-def]
    _group, pages, actions = setup
    bar = pages[0].add_bar
    assert bar is not None
    bar.url_edit.setText("https://x.test/v")
    bar.quality_box.setCurrentIndex(bar.quality_box.findData(Quality.P720))
    qtbot.mouseClick(bar.download_button, Qt.MouseButton.LeftButton)
    assert actions.calls == [("add", ("https://x.test/v", Quality.P720, None, None))]


def test_enter_key_triggers_add(setup, qtbot: QtBot) -> None:  # type: ignore[no-untyped-def]
    _group, pages, actions = setup
    bar = pages[0].add_bar
    assert bar is not None
    bar.url_edit.setText("https://x.test/v")
    qtbot.keyClick(bar.url_edit, Qt.Key.Key_Return)
    assert actions.calls[0][0] == "add"


def test_clear_url_input_resets_bar(setup) -> None:  # type: ignore[no-untyped-def]
    group, pages, _actions = setup
    bar = pages[0].add_bar
    assert bar is not None
    bar.url_edit.setText("https://x.test/v")
    bar.quality_box.setCurrentIndex(bar.quality_box.findData(Quality.P720))
    group.clear_url_input()
    assert bar.url_edit.text() == ""
    assert bar.quality_box.currentData() is Quality.BEST


def test_render_and_update_row_texts(setup) -> None:  # type: ignore[no-untyped-def]
    group, pages, actions = setup
    item = make_item(DownloadStatus.DOWNLOADING, 0.62)
    group.render_items([item])
    row = pages[0].row(item.id)
    assert row is not None
    assert row.percent_label.text() == "62 %"
    assert row.pause_button.isVisibleTo(row)
    assert not row.resume_button.isVisibleTo(row)
    row.pause_button.click()
    assert actions.calls[-1] == ("pause", (item.id,))
    item.status = DownloadStatus.PAUSED
    group.update_item(item)
    assert row.resume_button.isVisibleTo(row)
    assert "Paused" in row.meta_text()


def test_filters_split_items_between_pages(setup) -> None:  # type: ignore[no-untyped-def]
    group, pages, _actions = setup
    queue_page, scheduled_page, finished_page = pages
    downloading = make_item(DownloadStatus.DOWNLOADING, title="a")
    scheduled = make_item(DownloadStatus.SCHEDULED, title="b")
    scheduled.scheduled_at = NOW
    done = make_item(DownloadStatus.DONE, title="c")
    group.render_items([downloading, scheduled, done])
    assert queue_page.item_ids() == [downloading.id, scheduled.id]
    assert scheduled_page.item_ids() == [scheduled.id]
    assert finished_page.item_ids() == [done.id]
    downloading.status = DownloadStatus.DONE
    group.update_item(downloading)
    assert queue_page.item_ids() == [scheduled.id]
    assert finished_page.item_ids() == [done.id, downloading.id]
    group.remove_item(done.id)
    assert finished_page.item_ids() == [downloading.id]


def test_footer_parallel_controls_call_presenter(setup) -> None:  # type: ignore[no-untyped-def]
    _group, pages, actions = setup
    footer = pages[0].footer
    assert footer is not None
    footer.parallel_check.setChecked(False)
    assert actions.calls[-1] == ("set_parallel", (False, 3))
    assert not footer.max_spin.isEnabled()
    footer.parallel_check.setChecked(True)
    footer.max_spin.setValue(5)
    assert actions.calls[-1] == ("set_parallel", (True, 5))


def test_footer_speed_limit_and_pause_all(setup) -> None:  # type: ignore[no-untyped-def]
    group, pages, actions = setup
    footer = pages[0].footer
    assert footer is not None
    footer.speed_box.setCurrentIndex(footer.speed_box.findData(2048))
    assert actions.calls[-1] == ("set_speed_limit", (2048,))
    footer.pause_button.click()
    assert actions.calls[-1] == ("pause_all", ())
    group.set_footer(True, 3, 2048, True)
    footer.pause_button.click()
    assert actions.calls[-1] == ("resume_all", ())


def test_set_footer_does_not_echo_events(setup) -> None:  # type: ignore[no-untyped-def]
    group, _pages, actions = setup
    actions.calls.clear()
    group.set_footer(False, 7, 1024, False)
    assert actions.calls == []


def test_empty_state_visible_when_no_items(setup) -> None:  # type: ignore[no-untyped-def]
    group, pages, _actions = setup
    group.render_items([])
    assert pages[0].empty_label.isVisibleTo(pages[0])
    group.render_items([make_item(DownloadStatus.QUEUED)])
    assert not pages[0].empty_label.isVisibleTo(pages[0])


def test_summary_counts_all_items(setup) -> None:  # type: ignore[no-untyped-def]
    group, pages, _actions = setup
    group.render_items(
        [
            make_item(DownloadStatus.DOWNLOADING, title="a"),
            make_item(DownloadStatus.PAUSED, title="b"),
        ]
    )
    footer = pages[0].footer
    assert footer is not None
    assert footer.summary_label.text() == "1 downloading, 1 paused"
    assert footer.summary_label.toolTip() == "1 downloading, 1 paused"


def test_clear_finished_button(setup) -> None:  # type: ignore[no-untyped-def]
    _group, pages, actions = setup
    button = pages[2].clear_button
    assert button is not None
    button.click()
    assert actions.calls[-1] == ("clear_finished", ())
