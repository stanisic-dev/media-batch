from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image

HAS_FFMPEG = shutil.which("ffmpeg") is not None


def make_image(
    path: Path, size: tuple[int, int] = (400, 300), mode: str = "RGB", *, exif: bool = False
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new(mode, size, (30, 120, 200) if mode == "RGB" else (30, 120, 200, 128))
    # a bright square in the top-left quadrant so crops and rotations are observable
    for x in range(size[0] // 4):
        for y in range(size[1] // 4):
            img.putpixel((x, y), (250, 250, 20) if mode == "RGB" else (250, 250, 20, 255))
    kwargs = {}
    if exif:
        e = Image.Exif()
        e[0x010F] = "TestCam"  # Make
        e[0x0112] = 6  # Orientation: rotate 90 CW to display
        kwargs["exif"] = e.tobytes()
    fmt = {".jpg": "JPEG", ".png": "PNG", ".webp": "WEBP"}[path.suffix]
    img.save(path, fmt, **kwargs)
    return path


@pytest.fixture
def make_img(tmp_path: Path):  # type: ignore[no-untyped-def]
    def _make(name: str, size: tuple[int, int] = (400, 300), mode: str = "RGB", exif: bool = False) -> Path:
        return make_image(tmp_path / "in" / name, size, mode, exif=exif)

    return _make


@pytest.fixture
def logo(tmp_path: Path) -> Path:
    p = tmp_path / "logo.png"
    img = Image.new("RGBA", (200, 80), (0, 0, 0, 0))
    for x in range(20, 180):
        for y in range(20, 60):
            img.putpixel((x, y), (255, 255, 255, 255))
    img.save(p)
    return p


@pytest.fixture(scope="session")
def sample_video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    if not HAS_FFMPEG:
        pytest.skip("ffmpeg not installed")
    out = tmp_path_factory.mktemp("video") / "clip.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=320x240:rate=15:duration=2",
            "-pix_fmt",
            "yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            str(out),
        ],
        check=True,
    )
    return out
