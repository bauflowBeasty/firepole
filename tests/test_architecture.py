from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "firepole"
FORBIDDEN = ("import PySide6", "from PySide6", "qfluentwidgets")


@pytest.mark.parametrize("layer", ["domain", "presenters"])
def test_layer_does_not_import_qt(layer: str) -> None:
    offenders = [
        str(path.relative_to(SRC))
        for path in (SRC / layer).rglob("*.py")
        if any(token in path.read_text(encoding="utf-8") for token in FORBIDDEN)
    ]
    assert offenders == []


def test_domain_does_not_import_other_layers() -> None:
    offenders = [
        str(path.relative_to(SRC))
        for path in (SRC / "domain").rglob("*.py")
        for layer in ("services", "presenters", "views")
        if f"firepole.{layer}" in path.read_text(encoding="utf-8")
    ]
    assert offenders == []
