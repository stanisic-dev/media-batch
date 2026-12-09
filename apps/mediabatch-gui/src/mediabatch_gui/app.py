"""Entry point: ``media-batch`` (or ``python -m mediabatch_gui``)."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from . import icons
from .main_window import MainWindow


def main(argv: list[str] | None = None) -> int:
    args = sys.argv if argv is None else argv
    QCoreApplication.setOrganizationName("stanisic-dev")
    QCoreApplication.setApplicationName("media-batch")
    app = QApplication.instance() or QApplication(args)
    assert isinstance(app, QApplication)
    app.setWindowIcon(icons.app_icon())
    font = QFont()
    font.setFamilies(["Inter", "Segoe UI", "SF Pro Text", "Noto Sans", "DejaVu Sans"])
    font.setPointSizeF(10)
    app.setFont(font)
    window = MainWindow()
    extra = [Path(a) for a in args[1:] if not a.startswith("-")]
    if extra:
        window.add_paths(extra)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
