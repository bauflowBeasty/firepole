from pathlib import Path

import pytest

from firepole.domain.models import CloseAction
from firepole.presenters.shell_presenter import ShellPresenter, TrayNotice
from firepole.services.repositories import JsonFile
from firepole.services.settings_store import SettingsStore


class FakeShellView:
    def __init__(self, calls: list[str]) -> None:
        self.calls = calls
        self.visible = False
        self.answer: tuple[CloseAction, bool] | None = None
        self.notices: list[tuple[TrayNotice, str]] = []
        self.tray_paused: list[bool] = []

    def show_window(self) -> None:
        self.visible = True
        self.calls.append("show")

    def hide_window(self) -> None:
        self.visible = False
        self.calls.append("hide")

    def is_window_visible(self) -> bool:
        return self.visible

    def ask_close_action(self) -> tuple[CloseAction, bool] | None:
        self.calls.append("ask")
        return self.answer

    def show_tray_notice(self, notice: TrayNotice, detail: str = "") -> None:
        self.notices.append((notice, detail))

    def set_tray_paused(self, all_paused: bool) -> None:
        self.tray_paused.append(all_paused)

    def quit_application(self) -> None:
        self.calls.append("quit")

    def restart_application(self) -> None:
        self.calls.append("restart")


class FakeQueue:
    def __init__(self, calls: list[str]) -> None:
        self.calls = calls
        self.paused = False

    def shutdown(self) -> None:
        self.calls.append("shutdown")

    def pause_all(self) -> None:
        self.paused = True
        self.calls.append("pause_all")

    def resume_all(self) -> None:
        self.paused = False
        self.calls.append("resume_all")

    def all_paused(self) -> bool:
        return self.paused


@pytest.fixture
def env(
    tmp_path: Path,
) -> tuple[ShellPresenter, FakeShellView, FakeQueue, SettingsStore, list[str]]:
    calls: list[str] = []
    view = FakeShellView(calls)
    queue = FakeQueue(calls)
    store = SettingsStore(JsonFile(tmp_path / "s.json"), tmp_path)
    presenter = ShellPresenter(view, store, queue)
    presenter.start(minimized=False)
    calls.clear()
    return presenter, view, queue, store, calls


def test_close_ask_remember_quit_saves_and_quits(env) -> None:  # type: ignore[no-untyped-def]
    presenter, view, _queue, store, calls = env
    view.answer = (CloseAction.QUIT, True)
    presenter.close_requested()
    assert calls == ["ask", "shutdown", "quit"]
    assert store.get().close_action is CloseAction.QUIT


def test_close_ask_without_remember_keeps_asking(env) -> None:  # type: ignore[no-untyped-def]
    presenter, view, _queue, store, calls = env
    view.answer = (CloseAction.TRAY, False)
    presenter.close_requested()
    assert calls == ["ask", "hide"]
    assert store.get().close_action is CloseAction.ASK


def test_close_ask_cancelled_does_nothing(env) -> None:  # type: ignore[no-untyped-def]
    presenter, view, _queue, _store, calls = env
    view.answer = None
    presenter.close_requested()
    assert calls == ["ask"]


def test_close_tray_hides_and_notifies_once(env) -> None:  # type: ignore[no-untyped-def]
    presenter, view, _queue, store, calls = env
    store.update(close_action=CloseAction.TRAY)
    presenter.close_requested()
    presenter.tray_open_requested()
    presenter.close_requested()
    assert calls == ["hide", "show", "hide"]
    assert view.notices == [(TrayNotice.STILL_RUNNING, "")]
    assert store.get().tray_notice_shown


def test_close_quit_setting_quits_without_asking(env) -> None:  # type: ignore[no-untyped-def]
    presenter, _view, _queue, store, calls = env
    store.update(close_action=CloseAction.QUIT)
    presenter.close_requested()
    assert calls == ["shutdown", "quit"]


def test_finished_notice_only_when_hidden(env) -> None:  # type: ignore[no-untyped-def]
    presenter, view, _queue, _store, _calls = env
    view.visible = True
    presenter.download_finished("Song")
    assert view.notices == []
    view.visible = False
    presenter.download_finished("Song")
    assert view.notices == [(TrayNotice.DOWNLOAD_FINISHED, "Song")]


def test_start_minimized_keeps_hidden(tmp_path: Path) -> None:
    calls: list[str] = []
    view = FakeShellView(calls)
    store = SettingsStore(JsonFile(tmp_path / "s.json"), tmp_path)
    ShellPresenter(view, store, FakeQueue(calls)).start(minimized=True)
    assert "show" not in calls
    ShellPresenter(view, store, FakeQueue(calls)).start(minimized=False)
    assert calls.count("show") == 1


def test_second_instance_shows_window(env) -> None:  # type: ignore[no-untyped-def]
    presenter, _view, _queue, _store, calls = env
    presenter.second_instance_started()
    assert calls == ["show"]


def test_tray_toggle_pause(env) -> None:  # type: ignore[no-untyped-def]
    presenter, view, queue, _store, calls = env
    presenter.tray_toggle_pause_requested()
    presenter.tray_toggle_pause_requested()
    assert calls == ["pause_all", "resume_all"]
    assert view.tray_paused[-2:] == [True, False]


def test_restart_shuts_down_first(env) -> None:  # type: ignore[no-untyped-def]
    presenter, _view, _queue, _store, calls = env
    presenter.restart_requested()
    assert calls == ["shutdown", "restart"]
