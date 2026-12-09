from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings

from mediabatch_gui.main_window import MainWindow


@pytest.fixture
def window(qtbot, tmp_path: Path) -> Iterator[MainWindow]:  # type: ignore[no-untyped-def]
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    win = MainWindow(settings)
    qtbot.addWidget(win)
    win.out_dir.setText(str(tmp_path / "out"))
    win.workers.setValue(2)
    win.show()
    yield win
    if win.controller.running:
        win.controller.cancel()
        win.controller.wait(10)
