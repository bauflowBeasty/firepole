from pathlib import Path
from typing import Any

import pytest
from pytestqt.qtbot import QtBot

from firepole.domain.models import CloseAction, Quality, Settings
from firepole.services.ports import UpdateResult
from firepole.views.settings_page import SettingsPage


class RecordingActions:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    def __getattr__(self, name: str) -> Any:
        def record(*args: Any) -> None:
            self.calls.append((name, args))

        return record


@pytest.fixture
def page(qtbot: QtBot) -> tuple[SettingsPage, RecordingActions]:
    widget = SettingsPage()
    qtbot.addWidget(widget)
    actions = RecordingActions()
    widget.set_actions(actions)
    widget.show_settings(
        Settings(download_dir=Path("C:/Videos/Firepole")), ["en", "es"], True, "2026.11.01"
    )
    actions.calls.clear()
    return widget, actions


def test_render_shows_values(page) -> None:  # type: ignore[no-untyped-def]
    widget, _actions = page
    assert widget.folder_card.contentLabel.text() == str(Path("C:/Videos/Firepole"))
    assert widget.quality_box.currentData() is Quality.BEST
    assert not widget.close_switch.isChecked()
    assert widget.language_box.currentData() == "en"
    assert "2026.11.01" in widget.engine_card.contentLabel.text()


def test_settings_switch_calls_presenter(page) -> None:  # type: ignore[no-untyped-def]
    widget, actions = page
    widget.close_switch.setChecked(True)
    assert actions.calls == [("set_close_completely", (True,))]


def test_render_close_quit_checks_switch(page) -> None:  # type: ignore[no-untyped-def]
    widget, actions = page
    widget.show_settings(
        Settings(download_dir=Path("C:/v"), close_action=CloseAction.QUIT), ["en"], True, None
    )
    assert widget.close_switch.isChecked()
    assert actions.calls == []


def test_quality_and_language_call_presenter(page) -> None:  # type: ignore[no-untyped-def]
    widget, actions = page
    widget.quality_box.setCurrentIndex(widget.quality_box.findData(Quality.P720))
    widget.language_box.setCurrentIndex(widget.language_box.findData("es"))
    assert actions.calls == [
        ("set_default_quality", (Quality.P720,)),
        ("set_language", ("es",)),
    ]


def test_autostart_disabled_when_unsupported(page) -> None:  # type: ignore[no-untyped-def]
    widget, _actions = page
    widget.show_settings(Settings(download_dir=Path("C:/v")), ["en"], False, None)
    assert not widget.autostart_switch.isEnabled()
    assert widget.autostart_card.contentLabel.text() == "Available in the packaged app"


def test_update_button_disabled_while_running(page) -> None:  # type: ignore[no-untyped-def]
    widget, actions = page
    widget.update_button.click()
    assert actions.calls == [("update_ytdlp", ())]
    widget.show_update_running()
    assert not widget.update_button.isEnabled()
    widget.show_update_result(UpdateResult(False, None, "no network"))
    assert widget.update_button.isEnabled()
