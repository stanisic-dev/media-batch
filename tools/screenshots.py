"""Drive the real app with a demo batch and grab real window screenshots.

Run under a display (``make screenshots`` wraps it in xvfb-run):

    python tools/screenshots.py docs/media            # PNG screenshots, dark + light
    python tools/screenshots.py out --clip            # paced run for screen recording (no grabs)
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).parent))
from make_demo_media import build

from mediabatch.encode import Format
from mediabatch.pipeline import Pipeline
from mediabatch_gui.main_window import MainWindow
from mediabatch_gui.theme import THEMES

W, H = 1440, 900


class Script:
    """A tiny timeline: each step runs after the previous one, with a delay."""

    def __init__(self, app: QApplication) -> None:
        self.app = app
        self.steps: list[tuple[int, Callable[[], None]]] = []

    def then(self, ms: int, fn: Callable[[], None]) -> Script:
        self.steps.append((ms, fn))
        return self

    def wait_until(self, cond: Callable[[], bool], fn: Callable[[], None], poll: int = 50) -> Script:
        def check() -> None:
            if cond():
                fn()
                self._next()
            else:
                QTimer.singleShot(poll, check)

        self.steps.append((-1, check))
        return self

    def run(self) -> None:
        self._i = 0
        self._next()
        self.app.exec()

    def _next(self) -> None:
        if self._i >= len(self.steps):
            self.app.quit()
            return
        ms, fn = self.steps[self._i]
        self._i += 1
        if ms < 0:
            QTimer.singleShot(0, fn)
        else:
            QTimer.singleShot(ms, lambda: (fn(), self._next()))


def montage(folder: Path, dst: Path) -> None:
    """A strip of real outputs from the dark run: three resized + watermarked images and a GIF frame."""
    from PIL import Image, ImageDraw

    picks = sorted(folder.rglob("*.webp"))
    chosen = [p for p in picks if "product" in p.name][:1] + [p for p in picks if "summer" in p.name][:2]
    chosen += [p for p in picks if "team" in p.name][:1]
    gifs = sorted(folder.rglob("*.gif"))
    tiles: list[Image.Image] = []
    for p in chosen:
        with Image.open(p) as im:
            tiles.append(im.convert("RGB").resize((360, 450)))
    if gifs:
        with Image.open(gifs[0]) as g:
            g.seek(min(10, getattr(g, "n_frames", 1) - 1))
            frame = g.convert("RGB")
            frame.thumbnail((360, 450))
            tile = Image.new("RGB", (360, 450), (11, 16, 32))
            tile.paste(frame, (0, (450 - frame.height) // 2))
            tiles.append(tile)
    pad = 24
    sheet = Image.new("RGB", (pad + len(tiles) * (360 + pad), 450 + 2 * pad), (2, 5, 11))
    d = ImageDraw.Draw(sheet)
    for i, t in enumerate(tiles):
        x = pad + i * (360 + pad)
        sheet.paste(t, (x, pad))
        d.rounded_rectangle((x - 1, pad - 1, x + 360, pad + 450), radius=6, outline=(28, 42, 68), width=2)
    sheet.save(dst)


def main() -> None:
    out = Path(sys.argv[1]).resolve()
    clip = "--clip" in sys.argv
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.gettempdir()) / "media-batch-demo"
    shutil.rmtree(work, ignore_errors=True)
    demo = build(work / "demo", scale=1.0)
    app = QApplication.instance() or QApplication(sys.argv)
    assert isinstance(app, QApplication)
    settings = QSettings(str(work / "settings.ini"), QSettings.Format.IniFormat)
    win = MainWindow(settings)
    win.setGeometry(0, 0, W, H)
    win.out_dir.setText(str(work / "out"))
    second_out = work / "out-light"
    win.workers.setValue(3)
    win.show()
    s = Script(app)
    pipeline = Pipeline(
        preset="ig-portrait",
        format=Format.WEBP,
        quality=80,
        watermark=str(demo / "sample-logo.png"),
        watermark_scale=0.22,
        rename="{parent}_{n:03}_{preset}",
        video_gif=True,
        gif_duration=2.5,
    )

    def grab(name: str) -> Callable[[], None]:
        return lambda: None if clip else win.grab().save(str(out / f"{name}.png"))

    def theme(name: str) -> Callable[[], None]:
        return lambda: win.apply_theme(THEMES[name])

    def start() -> None:
        win.start(win.panel.pipeline(), Path(win.out_dir.text()))

    def select(i: int) -> Callable[[], None]:
        return lambda: win.table.selectRow(i)

    def reset() -> None:
        win.out_dir.setText(str(second_out))
        win.clear()
        win.add_paths([demo / "shoot"])

    pace = 900 if clip else 250
    s.then(pace, grab("01-empty-dark"))
    s.then(pace, lambda: win.panel.load(pipeline))
    s.then(pace, lambda: win.add_paths([demo / "shoot"]))
    s.then(pace * 2, grab("02-loaded-dark"))
    s.then(pace, start)
    s.wait_until(lambda: win.progress.value() >= 7, grab("03-running-dark"))
    s.then(10, win._cancel_clicked)
    s.then(150, grab("04-confirm-dark"))
    s.then(pace, win.overlay.close_overlay)
    s.wait_until(lambda: not win.controller.running, lambda: None)
    s.then(pace, select(3))
    s.then(pace, grab("05-done-dark"))
    s.then(pace * 2, theme("light"))
    s.then(pace, reset)
    s.then(pace, start)
    s.wait_until(lambda: win.progress.value() >= 9, grab("06-running-light"))
    s.wait_until(lambda: not win.controller.running, lambda: None)
    s.then(pace, select(9))
    s.then(pace * 2, grab("07-done-light"))
    s.then(pace * 2, lambda: None)
    s.run()
    if not clip:
        montage(work / "out", out / "08-outputs.png")
    print(f"screens in {out}; outputs in {work / 'out'}")


if __name__ == "__main__":
    main()
