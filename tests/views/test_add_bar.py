from pathlib import Path

from pytestqt.qtbot import QtBot

from firepole.domain.models import Quality
from firepole.views.add_bar import AddBar


def test_settings_change_keeps_quality_picked_for_the_link(qtbot: QtBot) -> None:
    bar = AddBar()
    qtbot.addWidget(bar)
    bar.set_defaults(Path("C:/v"), Quality.BEST)
    bar.quality_box.setCurrentIndex(bar.quality_box.findData(Quality.P720))
    bar.set_defaults(Path("C:/v"), Quality.BEST)
    assert bar.quality_box.currentData() is Quality.P720
    bar.reset()
    assert bar.quality_box.currentData() is Quality.BEST


def test_new_default_quality_applies_when_nothing_was_picked(qtbot: QtBot) -> None:
    bar = AddBar()
    qtbot.addWidget(bar)
    bar.set_defaults(Path("C:/v"), Quality.BEST)
    bar.set_defaults(Path("C:/v"), Quality.AUDIO_MP3)
    assert bar.quality_box.currentData() is Quality.AUDIO_MP3
