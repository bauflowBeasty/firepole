"""Draw the Firepole icon and save it as PNG and ICO.

Usage: python scripts/make_icon.py
"""

import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QImage,
    QImageWriter,
    QPainter,
    QPen,
    QPolygonF,
)

ROOT = Path(__file__).resolve().parents[1]
RESOURCES = ROOT / "src" / "firepole" / "resources"
BACKGROUND = QColor("#272727")
ACCENT = QColor("#4CC2FF")
ICO_SIZES = [16, 24, 32, 48, 64, 256]


def draw(size: int) -> QImage:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    s = size / 256
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(BACKGROUND)
    painter.drawRoundedRect(QRectF(8 * s, 8 * s, 240 * s, 240 * s), 52 * s, 52 * s)
    painter.setBrush(ACCENT)
    # A pole running floor to ceiling with a chevron sliding down it: the name, drawn.
    painter.drawRoundedRect(QRectF(118 * s, 40 * s, 20 * s, 168 * s), 10 * s, 10 * s)
    pen = QPen(ACCENT, 26 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPolyline(
        QPolygonF([QPointF(76 * s, 118 * s), QPointF(128 * s, 168 * s), QPointF(180 * s, 118 * s)])
    )
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(ACCENT)
    painter.drawRoundedRect(QRectF(64 * s, 204 * s, 128 * s, 14 * s), 7 * s, 7 * s)
    painter.end()
    return image


def main() -> int:
    QGuiApplication(sys.argv)
    RESOURCES.mkdir(parents=True, exist_ok=True)
    draw(256).save(str(RESOURCES / "firepole.png"))
    writer = QImageWriter(str(RESOURCES / "firepole.ico"), b"ico")
    for size in ICO_SIZES:
        if not writer.write(draw(size)):
            print(writer.errorString())
            return 1
    print(f"Wrote {RESOURCES / 'firepole.png'} and firepole.ico")
    return 0


if __name__ == "__main__":
    sys.exit(main())
