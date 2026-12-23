from pathlib import Path

from PySide6.QtCore import QCoreApplication, QLocale
from PySide6.QtWidgets import QApplication

from firepole.views.i18n import install_translators, remove_translators


def test_spanish_also_translates_qt_built_in_texts(qapp: QApplication, tmp_path: Path) -> None:
    install_translators(qapp, "es", tmp_path)
    try:
        assert QCoreApplication.translate("QPlatformTheme", "Cancel") == "Cancelar"
    finally:
        remove_translators(qapp)
        QLocale.setDefault(QLocale("en_US"))
    assert QCoreApplication.translate("QPlatformTheme", "Cancel") == "Cancel"
