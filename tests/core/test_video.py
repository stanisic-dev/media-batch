import shutil
from pathlib import Path

import pytest
from PIL import Image

from mediabatch import video
from mediabatch.cancel import Cancelled, CancelToken

HAS_FFMPEG = shutil.which("ffmpeg") is not None

pytestmark = pytest.mark.ffmpeg
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg not installed")


def test_parse_duration() -> None:
    assert video.parse_duration("  Duration: 00:01:02.50, start: 0") == pytest.approx(62.5)
    assert video.parse_duration("garbage") is None


def test_find_ffmpeg_env_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = tmp_path / "ffmpeg-custom"
    fake.write_text("")
    monkeypatch.setenv("MEDIABATCH_FFMPEG", str(fake))
    assert video.find_ffmpeg() == str(fake)
    monkeypatch.setenv("MEDIABATCH_FFMPEG", str(tmp_path / "missing"))
    monkeypatch.setattr(video.shutil, "which", lambda _n: "/usr/bin/ffmpeg")
    assert video.find_ffmpeg() == "/usr/bin/ffmpeg"


def test_find_ffmpeg_next_to_frozen_exe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import sys

    exe = tmp_path / "media-batch"
    (tmp_path / ("ffmpeg.exe" if video.os.name == "nt" else "ffmpeg")).write_text("")
    monkeypatch.delenv("MEDIABATCH_FFMPEG", raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    assert video.find_ffmpeg() is not None and "ffmpeg" in video.find_ffmpeg()  # type: ignore[operator]


@needs_ffmpeg
def test_probe_and_thumbnail(sample_video: Path, tmp_path: Path) -> None:
    ff = video.find_ffmpeg()
    assert ff
    assert video.probe_duration(ff, sample_video) == pytest.approx(2.0, abs=0.1)
    dst = tmp_path / "t.jpg"
    video.thumbnail(ff, sample_video, dst, at=0.5, width=160)
    with Image.open(dst) as im:
        assert im.size == (160, 120)
    secs = tmp_path / "s.png"
    video.thumbnail(ff, sample_video, secs, at=1.5, width=4000)
    with Image.open(secs) as im:
        assert im.size == (320, 240)  # never upscaled


@needs_ffmpeg
def test_gif(sample_video: Path, tmp_path: Path) -> None:
    ff = video.find_ffmpeg()
    assert ff
    dst = tmp_path / "p.gif"
    video.gif(ff, sample_video, dst, start=0.2, duration=1.0, fps=10, width=160)
    with Image.open(dst) as im:
        assert im.format == "GIF" and im.size[0] == 160
        assert getattr(im, "n_frames", 1) >= 9


def test_gif_validates(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        video.gif("ffmpeg", tmp_path / "a.mp4", tmp_path / "a.gif", duration=0)


@needs_ffmpeg
def test_bad_input_raises_ffmpeg_error(tmp_path: Path) -> None:
    ff = video.find_ffmpeg()
    assert ff
    bad = tmp_path / "bad.mp4"
    bad.write_bytes(b"not a video")
    with pytest.raises(video.FfmpegError):
        video.thumbnail(ff, bad, tmp_path / "x.jpg", at=1.5)
    assert not list(tmp_path.glob(".*part*"))


@needs_ffmpeg
def test_cancel_kills_ffmpeg(sample_video: Path, tmp_path: Path) -> None:
    ff = video.find_ffmpeg()
    assert ff
    tok = CancelToken()
    tok.cancel()
    with pytest.raises(Cancelled):
        # a lavfi source that would run for an hour; cancel must stop it within a poll tick
        video._run([ff, "-f", "lavfi", "-i", "testsrc2=duration=3600", "-f", "null", "-"], tok)


@needs_ffmpeg
def test_timeout(tmp_path: Path) -> None:
    ff = video.find_ffmpeg()
    assert ff
    with pytest.raises(video.FfmpegError, match="timed out"):
        video._run([ff, "-f", "lavfi", "-i", "testsrc2=duration=3600", "-f", "null", "-"], None, timeout=0.3)
