from collections.abc import Sequence
from pathlib import Path

from firepole.domain.models import CloseAction, Quality, Settings
from firepole.presenters.settings_presenter import SettingsPresenter
from firepole.services.ports import UpdateResult
from firepole.services.repositories import JsonFile
from firepole.services.settings_store import SettingsStore
from tests.fakes.fakes import FakeAutostart, FakeUpdater


class FakeSettingsView:
    def __init__(self) -> None:
        self.renders: list[tuple[Settings, list[str], bool, str | None]] = []
        self.update_running = 0
        self.results: list[UpdateResult] = []
        self.restart_answer = False
        self.asked = 0

    def show_settings(
        self,
        settings: Settings,
        languages: Sequence[str],
        autostart_supported: bool,
        ytdlp_version: str | None,
    ) -> None:
        self.renders.append((settings, list(languages), autostart_supported, ytdlp_version))

    def show_update_running(self) -> None:
        self.update_running += 1

    def show_update_result(self, result: UpdateResult) -> None:
        self.results.append(result)

    def ask_restart_for_language(self) -> bool:
        self.asked += 1
        return self.restart_answer


class Env:
    def __init__(self, tmp_path: Path, autostart: FakeAutostart | None = None) -> None:
        self.view = FakeSettingsView()
        self.store = SettingsStore(JsonFile(tmp_path / "s.json"), tmp_path)
        self.updater = FakeUpdater()
        self.autostart = autostart or FakeAutostart()
        self.restarts = 0
        self.presenter = SettingsPresenter(
            self.view,
            self.store,
            self.updater,
            self.autostart,
            ["en", "es"],
            lambda: "2026.11.01",
            self._restart,
        )
        self.presenter.start()

    def _restart(self) -> None:
        self.restarts += 1


def test_start_renders(tmp_path: Path) -> None:
    env = Env(tmp_path)
    settings, languages, supported, version = env.view.renders[-1]
    assert settings == env.store.get()
    assert languages == ["en", "es"] and supported and version == "2026.11.01"


def test_simple_setters(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.presenter.set_download_dir(tmp_path / "x")
    env.presenter.set_default_quality(Quality.P720)
    assert env.store.get().download_dir == tmp_path / "x"
    assert env.store.get().default_quality is Quality.P720


def test_set_close_completely_maps_actions(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.presenter.set_close_completely(True)
    assert env.store.get().close_action is CloseAction.QUIT
    env.presenter.set_close_completely(False)
    assert env.store.get().close_action is CloseAction.TRAY


def test_language_change_asks_and_restarts(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.view.restart_answer = True
    env.presenter.set_language("es")
    assert env.store.get().language == "es"
    assert env.view.asked == 1 and env.restarts == 1


def test_language_change_later(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.presenter.set_language("es")
    assert env.view.asked == 1 and env.restarts == 0


def test_language_same_value_no_prompt(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.presenter.set_language("en")
    assert env.view.asked == 0


def test_autostart_enable(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.presenter.set_start_with_windows(True)
    assert env.autostart.enabled == [True]
    assert env.store.get().start_with_windows


def test_autostart_failure_reverts(tmp_path: Path) -> None:
    env = Env(tmp_path, FakeAutostart(fail=True))
    env.presenter.set_start_with_windows(True)
    assert not env.store.get().start_with_windows
    assert not env.view.renders[-1][0].start_with_windows
    assert len(env.view.renders) == 2


def test_update_ytdlp_reports_result(tmp_path: Path) -> None:
    env = Env(tmp_path)
    env.presenter.update_ytdlp()
    assert env.view.update_running == 1
    assert env.updater.pending is not None
    result = UpdateResult(True, "2026.12.01", "")
    env.updater.pending(result)
    assert env.view.results == [result]
