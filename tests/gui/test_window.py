from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QMimeData, QPointF, QSettings, Qt, QUrl
from PySide6.QtGui import QDropEvent
from PySide6.QtWidgets import QApplication

from mediabatch.encode import Format
from mediabatch.pipeline import Pipeline, Status
from mediabatch_gui import icons
from mediabatch_gui.main_window import MainWindow
from mediabatch_gui.model import FileModel, human_size
from mediabatch_gui.theme import DARK, LIGHT, stylesheet


def test_starts_empty_with_run_disabled(window: MainWindow) -> None:
    assert window.model.rowCount() == 0
    assert not window.run_btn.isEnabled()
    assert window.empty.isVisible() and not window.table.isVisible()
    assert not window.cancel_btn.isVisible()


def test_add_folder_lists_media_only(window: MainWindow, make_img, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    make_img("a.jpg")
    make_img("sub/b.png")
    (tmp_path / "in" / "readme.txt").write_text("x")
    assert window.add_paths([tmp_path / "in"]) == 2
    assert window.model.rowCount() == 2
    assert window.run_btn.isEnabled()
    assert "2 images" in window.counts_label.text()
    assert window.add_paths([tmp_path / "in"]) == 0  # duplicates ignored
    assert window.toast.isVisible()


def test_drop_event_adds_files(window: MainWindow, make_img, qtbot) -> None:  # type: ignore[no-untyped-def]
    p = make_img("dropped.png")
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(p))])
    ev = QDropEvent(
        QPointF(10, 10),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    window.drop.dropEvent(ev)
    assert window.model.rows[0].path == p


def test_run_batch_to_completion(window: MainWindow, make_img, qtbot, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    for i in range(5):
        make_img(f"pic{i}.jpg", size=(1200, 900))
    window.add_paths([tmp_path / "in"])
    window.panel.load(Pipeline(preset="ig-square", format=Format.JPEG))
    with qtbot.waitSignal(window.controller.batch_finished, timeout=20000):
        window._run_clicked()
        assert window.cancel_btn.isVisible() or not window.controller.running
    qtbot.waitUntil(lambda: not window.controller.running)
    assert window.model.counts()[Status.OK] == 5
    assert window.progress.value() == 5
    assert "5 done" in window.stat.text()
    assert len(list((tmp_path / "out").glob("*.jpg"))) == 5
    assert window.run_btn.isEnabled()
    # per-file log on selection, then back to the batch log
    window.table.selectRow(2)
    assert window.log_title.text().startswith("Log · pic")
    assert "resized" in window.log.toPlainText()
    window.batch_log_btn.click()
    assert window.log_title.text() == "Batch log"
    assert "5 done" in window.log.toPlainText()


def test_failed_file_shows_in_red_and_log(window: MainWindow, qtbot, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    bad = tmp_path / "in" / "broken.png"
    bad.parent.mkdir()
    bad.write_bytes(b"nope")
    window.add_paths([bad])
    with qtbot.waitSignal(window.controller.batch_finished, timeout=10000):
        window._run_clicked()
    qtbot.waitUntil(lambda: not window.controller.running)
    assert window.model.rows[0].status is Status.FAILED
    window.table.selectRow(0)
    assert "UnidentifiedImageError" in window.log.toPlainText()


def test_cancel_asks_in_window_then_stops(window: MainWindow, make_img, qtbot, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    for i in range(40):
        make_img(f"big{i}.png", size=(2400, 1800))
    window.add_paths([tmp_path / "in"])
    window.workers.setValue(1)
    window.panel.load(Pipeline(preset="story", upscale=True, format=Format.PNG))
    window._run_clicked()
    qtbot.waitUntil(lambda: window.progress.value() >= 1, timeout=20000)
    window._cancel_clicked()
    assert window.overlay.is_open
    assert "Stop this batch?" in window.overlay.title.text()
    with qtbot.waitSignal(window.controller.batch_finished, timeout=20000):
        window.overlay.ok_btn.click()
    qtbot.waitUntil(lambda: not window.controller.running)
    counts = window.model.counts()
    assert counts[Status.CANCELLED] > 0
    assert counts[Status.OK] + counts[Status.CANCELLED] == 40
    assert "cancelled" in window.stat.text()


def test_overlay_escape_and_backdrop_close(window: MainWindow, make_img, qtbot, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    make_img("a.png")
    window.add_paths([tmp_path / "in"])
    window._clear_clicked()
    assert window.overlay.is_open
    qtbot.keyClick(window.overlay, Qt.Key.Key_Escape)
    assert not window.overlay.is_open
    assert window.model.rowCount() == 1
    window._clear_clicked()
    assert window.overlay.focused_button() is window.overlay.cancel_btn
    qtbot.keyClick(window.overlay, Qt.Key.Key_Tab)
    assert window.overlay.focused_button() is window.overlay.ok_btn
    qtbot.keyClick(window.overlay, Qt.Key.Key_Tab)
    assert window.overlay.focused_button() is window.overlay.cancel_btn
    qtbot.mouseClick(
        window.overlay,
        Qt.MouseButton.LeftButton,
        pos=window.overlay.rect().topLeft() + window.overlay.rect().center() / 10,
    )
    assert not window.overlay.is_open
    window._clear_clicked()
    window.overlay.ok_btn.click()
    assert window.model.rowCount() == 0
    assert window.empty.isVisible()


def test_run_without_files_or_logo_toasts(window: MainWindow, make_img, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    window._run_clicked()
    assert "Add some files" in window.toast.text.text()
    make_img("a.png")
    window.add_paths([tmp_path / "in"])
    window.panel.wm_card.set_on(True)
    window.panel.logo_path.setText("")
    window._run_clicked()
    assert "no logo" in window.toast.text.text()
    assert not window.controller.running


def test_theme_toggle_persists(window: MainWindow, tmp_path: Path, qtbot) -> None:  # type: ignore[no-untyped-def]
    assert window.theme is DARK
    window.toggle_theme()
    assert window.theme is LIGHT
    assert window.settings.value("theme") == "light"
    app = QApplication.instance()
    assert isinstance(app, QApplication) and LIGHT.surface in app.styleSheet()
    again = MainWindow(window.settings)
    qtbot.addWidget(again)
    assert again.theme is LIGHT


def test_pipeline_is_saved_and_restored(window: MainWindow, qtbot, tmp_path: Path, logo: Path) -> None:  # type: ignore[no-untyped-def]
    p = Pipeline(
        preset="x-post",
        format=Format.AVIF,
        quality=60,
        watermark=str(logo),
        rename="{n:03}_{stem}",
        video_gif=True,
        video_thumbnail=False,
    )
    window.panel.load(p)
    window._save_pipeline()
    again = MainWindow(QSettings(window.settings.fileName(), QSettings.Format.IniFormat))
    qtbot.addWidget(again)
    got = again.panel.pipeline()
    assert (got.preset, got.format, got.quality, got.watermark, got.rename) == (
        "x-post",
        Format.AVIF,
        60,
        str(logo),
        "{n:03}_{stem}",
    )
    assert got.video_gif and not got.video_thumbnail


def test_close_while_running_asks_first(window: MainWindow, make_img, qtbot, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    for i in range(30):
        make_img(f"c{i}.png", size=(2000, 1500))
    window.add_paths([tmp_path / "in"])
    window.workers.setValue(1)
    window.panel.load(Pipeline(preset="story", upscale=True, format=Format.PNG))
    window._run_clicked()
    assert window.controller.running
    window.close()
    assert window.overlay.is_open and window.isVisible()
    window.overlay.ok_btn.click()
    assert not window.controller.running
    assert not window.isVisible()


def test_model_basics() -> None:
    m = FileModel(DARK)
    assert m.headerData(1, Qt.Orientation.Horizontal) == "File"
    assert m.headerData(0, Qt.Orientation.Vertical) is None
    assert human_size(10) == "10 B" and human_size(2048) == "2.0 KB" and human_size(5 * 1024**3) == "5.0 GB"
    assert m.add([Path("/definitely/missing.png")]) == 0


@pytest.mark.parametrize("theme", [DARK, LIGHT])
def test_stylesheet_and_icons_render(theme, qtbot) -> None:  # type: ignore[no-untyped-def]
    assets = icons.stylesheet_assets(theme.name, theme.accent, theme.muted, theme.surface)
    css = stylesheet(theme, assets)
    assert theme.bg in css and assets["chevron"] in css
    for name in icons.NAMES:
        assert not icons.pixmap(name, theme.accent, 20).isNull()
    assert not icons.app_icon().isNull()
