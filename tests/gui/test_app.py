from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from mediabatch_gui import app


def test_main_opens_window_with_cli_paths(
    qtbot, make_img, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:  # type: ignore[no-untyped-def]
    # A real ``app.exec()`` + ``quit()`` inside the test session leaves Qt's animation
    # timer stopped for every later test, so the event loop is replaced by a stub.
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.delenv("MEDIABATCH_SMOKE", raising=False)
    monkeypatch.setattr(QApplication, "exec", staticmethod(lambda: 0))
    make_img("a.png")
    assert app.main(["media-batch", str(tmp_path / "in"), "--ignored-flag"]) == 0
    windows = [w for w in QApplication.topLevelWidgets() if w.windowTitle() == "media-batch"]
    assert len(windows) == 1
    window = windows[0]
    qtbot.addWidget(window)
    assert window.isVisible()
    assert window.model.rowCount() == 1  # type: ignore[attr-defined]
    window.close()


def test_smoke_env_schedules_exit(qtbot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setenv("MEDIABATCH_SMOKE", "1")
    monkeypatch.setattr(QApplication, "exec", staticmethod(lambda: 0))
    assert app.main(["media-batch"]) == 0
    window = next(
        w for w in QApplication.topLevelWidgets() if w.windowTitle() == "media-batch" and w.isVisible()
    )
    qtbot.addWidget(window)
    qtbot.waitUntil(lambda: not window.isVisible(), timeout=5000)
