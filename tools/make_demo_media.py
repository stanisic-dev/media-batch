"""Generate a demo set of 'photos', two short clips and a neutral logo. Everything is drawn here; no third-party media."""

from __future__ import annotations

import math
import random
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

PALETTES = [
    ((14, 30, 72), (238, 132, 92), (255, 214, 150)),  # dusk
    ((10, 60, 90), (90, 190, 200), (240, 250, 230)),  # lagoon
    ((40, 20, 70), (180, 90, 200), (255, 200, 240)),  # violet
    ((20, 50, 30), (120, 180, 90), (250, 240, 190)),  # meadow
    ((60, 30, 20), (220, 120, 40), (255, 230, 170)),  # desert
]


def landscape(w: int, h: int, seed: int) -> Image.Image:
    rnd = random.Random(seed)
    top, mid, glow = PALETTES[seed % len(PALETTES)]
    img = Image.new("RGB", (w, h))
    px = img.load()
    assert px is not None
    for y in range(h):
        t = y / h
        c = tuple(round(top[i] + (mid[i] - top[i]) * min(1, t * 1.4)) for i in range(3))
        for x in range(0, w, 4):
            px[x, y] = c  # type: ignore[index]
    img = img.resize((w // 4, h)).resize((w, h))
    d = ImageDraw.Draw(img, "RGBA")
    sx, sy, r = rnd.uniform(0.2, 0.8) * w, rnd.uniform(0.25, 0.45) * h, rnd.uniform(0.06, 0.1) * w
    for k in range(12, 0, -1):
        a = round(18 * (13 - k) / 12)
        d.ellipse((sx - r * k / 4, sy - r * k / 4, sx + r * k / 4, sy + r * k / 4), fill=(*glow, a))
    d.ellipse((sx - r, sy - r, sx + r, sy + r), fill=(*glow, 255))
    for layer in range(4):
        base = h * (0.55 + layer * 0.11)
        shade = tuple(max(0, round(top[i] * (0.9 - layer * 0.18))) for i in range(3))
        pts = [(0, h)]
        x = 0.0
        while x <= w:
            pts.append(
                (x, base - abs(math.sin(x / w * rnd.uniform(3, 7) + layer)) * h * rnd.uniform(0.05, 0.16))
            )
            x += w / 40
        pts.append((w, h))
        d.polygon(pts, fill=(*shade, 235))
    return img.filter(ImageFilter.GaussianBlur(1.2))


def product(w: int, h: int, seed: int) -> Image.Image:
    rnd = random.Random(seed)
    bg = PALETTES[seed % len(PALETTES)][2]
    img = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy = w / 2, h / 2
    d.ellipse((cx - w * 0.28, cy + h * 0.22, cx + w * 0.28, cy + h * 0.3), fill=(0, 0, 0, 45))
    col = PALETTES[(seed + 2) % len(PALETTES)][1]
    rw, rh = w * rnd.uniform(0.16, 0.22), h * rnd.uniform(0.3, 0.38)
    d.rounded_rectangle((cx - rw, cy - rh, cx + rw, cy + h * 0.25), radius=int(w * 0.05), fill=(*col, 255))
    d.rounded_rectangle(
        (cx - rw * 0.5, cy - rh - h * 0.06, cx + rw * 0.5, cy - rh + 8), radius=20, fill=(40, 40, 50, 255)
    )
    d.rectangle((cx - rw * 0.75, cy - rh * 0.2, cx + rw * 0.75, cy + rh * 0.25), fill=(255, 255, 255, 200))
    return img.filter(ImageFilter.GaussianBlur(0.8))


def logo(path: Path) -> None:
    """A neutral demo mark: a rounded square and the word SAMPLE. Not anyone's brand."""
    img = Image.new("RGBA", (640, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((10, 20, 170, 180), radius=44, fill=(255, 255, 255, 235))
    d.rounded_rectangle((52, 62, 128, 138), radius=18, fill=(15, 23, 42, 255))
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 96)
    except OSError:
        font = ImageFont.load_default(96)
    d.text((196, 46), "SAMPLE", font=font, fill=(255, 255, 255, 235))
    img.save(path)


def video(path: Path, source: str, seconds: int = 6) -> None:
    ff = shutil.which("ffmpeg")
    if not ff:
        return
    subprocess.run(
        [
            ff,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            source,
            "-t",
            str(seconds),
            "-vf",
            "format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "26",
            str(path),
        ],
        check=True,
    )


def build(root: Path, scale: float = 1.0) -> Path:
    if root.exists():
        shutil.rmtree(root)
    shoot = root / "shoot"
    for sub in ("summer-trip", "product", "team-offsite"):
        (shoot / sub).mkdir(parents=True)
    w, h = round(3200 * scale), round(2133 * scale)
    for i in range(9):
        exif = Image.Exif()
        exif[0x010F] = "DemoCam"
        exif[0x0110] = "DC-1"
        landscape(w, h, i).save(
            shoot / "summer-trip" / f"IMG_{4100 + i}.jpg", quality=92, exif=exif.tobytes()
        )
    for i in range(6):
        product(round(2400 * scale), round(2400 * scale), i).save(
            shoot / "product" / f"bottle-{i + 1:02}.png"
        )
    for i in range(5):
        landscape(h, w, 20 + i).save(shoot / "team-offsite" / f"DSC0{510 + i}.jpg", quality=90)
    video(shoot / "summer-trip" / "drone-pass.mp4", "mandelbrot=size=1280x720:rate=30")
    video(shoot / "team-offsite" / "timelapse.mp4", "cellauto=size=1280x720:rate=30:rule=110")
    logo(root / "sample-logo.png")
    return root


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("_demo")
    build(out)
    print(out)
