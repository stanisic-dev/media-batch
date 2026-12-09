from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from mediabatch_gui import app


def test_main_opens_window_with_cli_paths(
    qtbot, make_img, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    make_img("a.png")
    seen: list[int] = []

    def close_all() -> None:
        for w in QApplication.topLevelWidgets():
            if w.windowTitle() == "media-batch":
                seen.append(w.model.rowCount())  # type: ignore[attr-defined]
                w.close()
        QApplication.quit()

    QTimer.singleShot(300, close_all)
    assert app.main(["media-batch", str(tmp_path / "in"), "--ignored-flag"]) == 0
    assert seen == [1]
