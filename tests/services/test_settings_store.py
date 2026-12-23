from pathlib import Path

import pytest

from firepole.domain.models import Settings
from firepole.services.repositories import JsonFile
from firepole.services.settings_store import SettingsStore


class Recorder:
    def __init__(self) -> None:
        self.received: list[Settings] = []

    def settings_changed(self, settings: Settings) -> None:
        self.received.append(settings)


def test_settings_store_defaults_when_missing(tmp_path: Path) -> None:
    store = SettingsStore(JsonFile(tmp_path / "settings.json"), tmp_path / "Videos")
    assert store.get() == Settings(download_dir=tmp_path / "Videos")


def test_settings_store_update_saves_and_notifies(tmp_path: Path) -> None:
    file = tmp_path / "settings.json"
    store = SettingsStore(JsonFile(file), tmp_path)
    recorder = Recorder()
    store.subscribe(recorder)
    result = store.update(max_parallel=5)
    assert result.max_parallel == 5
    assert [s.max_parallel for s in recorder.received] == [5]
    assert SettingsStore(JsonFile(file), tmp_path).get().max_parallel == 5


def test_settings_store_unknown_field_raises(tmp_path: Path) -> None:
    store = SettingsStore(JsonFile(tmp_path / "settings.json"), tmp_path)
    with pytest.raises(ValueError):
        store.update(nope=1)
