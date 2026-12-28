"""Render the website's vector G at native Windows icon sizes using Studio's Qt."""
from pathlib import Path
import struct

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parents[1]
SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)


def render(svg, size):
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    with QPainter(image) as painter:
        svg.render(painter)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer, "PNG"):
        raise RuntimeError("Qt could not render the icon")
    return bytes(buffer.data())


def build():
    svg = QSvgRenderer(str(ROOT / "website/favicon.svg"))
    if not svg.isValid():
        raise ValueError("Invalid Greg mark")
    # ICO stores an image directory followed by PNGs. Zero represents 256 px.
    header = struct.pack("<HHH", 0, 1, len(SIZES))
    data = bytearray()
    for size in SIZES:
        png = render(svg, size)
        offset = 6 + 16 * len(SIZES) + len(data)
        header += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(png), offset)
        data.extend(png)
    (ROOT / "website/favicon.ico").write_bytes(header + data)


if __name__ == "__main__":
    build()
