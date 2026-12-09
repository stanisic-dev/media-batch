"""Render the app mark (icons.MARK_SVG) into packaging/media-batch.ico and a 512 px PNG."""

from __future__ import annotations

import io
import sys
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtWidgets import QApplication

from mediabatch_gui.icons import MARK_SVG, render_svg


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parents[1] / "packaging"
    out.mkdir(parents=True, exist_ok=True)
    _app = QApplication.instance() or QApplication([])
    pm = render_svg(MARK_SVG, 512, 1.0)
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    pm.save(buf, "PNG")
    img = Image.open(io.BytesIO(bytes(buf.data().data()))).convert("RGBA")
    img.save(out / "media-batch.png")
    img.save(out / "media-batch.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
    print(out / "media-batch.ico")


if __name__ == "__main__":
    main()
