import os
from collections.abc import Iterator

import pytest
from PySide6.QtCore import QLocale

os.environ.setdefault("FIREPOLE_NO_ANIMATIONS", "1")


@pytest.fixture(autouse=True)
def english_locale() -> Iterator[None]:
    previous = QLocale()
    QLocale.setDefault(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
    yield
    QLocale.setDefault(previous)
