"""Loading of interface translations."""

import re
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
from PySide6.QtWidgets import QApplication
from qfluentwidgets import FluentTranslator

SOURCE_LANGUAGE = "en"
_QM_PATTERN = re.compile(r"firepole_([a-z]{2,3}(?:_[A-Z]{2})?)\.qm")
_installed: list[QTranslator] = []


def available_languages(translations_dir: Path) -> list[str]:
    """List the language codes the interface can use.

    Args:
        translations_dir: Folder with compiled ``firepole_<code>.qm`` files.

    Returns:
        ``en`` first, then every compiled language in alphabetical order.
    """
    codes = []
    if translations_dir.is_dir():
        for path in translations_dir.iterdir():
            match = _QM_PATTERN.fullmatch(path.name)
            if match:
                codes.append(match.group(1))
    return [SOURCE_LANGUAGE, *sorted(c for c in codes if c != SOURCE_LANGUAGE)]


def install_translators(app: QApplication, language: str, translations_dir: Path) -> None:
    """Translate the interface and set number and date formats for a language.

    Args:
        app: The running application.
        language: Language code such as ``en`` or ``es``.
        translations_dir: Folder with compiled translations.
    """
    locale = QLocale(language)
    QLocale.setDefault(locale)
    fluent = FluentTranslator(locale)
    app.installTranslator(fluent)
    _installed.append(fluent)
    if language == SOURCE_LANGUAGE:
        return
    qt_dir = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    for translator, file in (
        (QTranslator(), str(Path(qt_dir) / f"qtbase_{language}.qm")),
        (QTranslator(), str(translations_dir / f"firepole_{language}.qm")),
    ):
        if translator.load(file):
            app.installTranslator(translator)
            _installed.append(translator)


def remove_translators(app: QApplication) -> None:
    """Undo :func:`install_translators`.

    Args:
        app: The running application.
    """
    while _installed:
        app.removeTranslator(_installed.pop())
