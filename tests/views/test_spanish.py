import subprocess
import sys
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication, QTranslator
from PySide6.QtWidgets import QApplication

from firepole.domain.models import DownloadStatus, Quality, new_item
from firepole.views.texts import quality_label, status_label

ROOT = Path(__file__).resolve().parents[2]
TS_FILE = ROOT / "src" / "firepole" / "i18n" / "firepole_es.ts"


@pytest.fixture
def spanish(qapp: QApplication) -> Iterator[None]:
    subprocess.run([sys.executable, str(ROOT / "scripts" / "build_translations.py")], check=True)
    translator = QTranslator()
    assert translator.load(str(TS_FILE.with_suffix(".qm")))
    QCoreApplication.installTranslator(translator)
    yield
    QCoreApplication.removeTranslator(translator)


def test_spanish_translation_loads(spanish: None) -> None:
    item = new_item("https://x.test/v", Quality.BEST, Path("C:/v"), 0, datetime.now(UTC))
    item.status = DownloadStatus.PAUSED
    assert status_label(item, datetime.now(UTC)) == "En pausa"
    assert quality_label(Quality.BEST) == "Mejor calidad"


def test_no_unfinished_translations() -> None:
    unfinished = [
        message.findtext("source")
        for message in ET.parse(TS_FILE).getroot().iter("message")
        if message.find("translation") is None
        or message.find("translation").get("type") == "unfinished"  # type: ignore[union-attr]
    ]
    assert unfinished == []
