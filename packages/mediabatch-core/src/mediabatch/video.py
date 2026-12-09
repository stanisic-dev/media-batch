"""Video thumbnails and GIF previews through the ffmpeg command line."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path

from .cancel import Cancelled, CancelToken

_DURATION = re.compile(r"Duration:\s*(\d+):(\d{2}):(\d{2}(?:\.\d+)?)")
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # no console flash on Windows


class FfmpegError(RuntimeError):
    pass


def find_ffmpeg() -> str | None:
    """``MEDIABATCH_FFMPEG``, then an ``ffmpeg`` next to the frozen exe, then ``PATH``."""
    env = os.environ.get("MEDIABATCH_FFMPEG")
    if env and Path(env).is_file():
        return env
    import sys

    if getattr(sys, "frozen", False):
        bundled = Path(sys.executable).with_name("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
        if bundled.is_file():
            return str(bundled)
    return shutil.which("ffmpeg")


def parse_duration(stderr: str) -> float | None:
    m = _DURATION.search(stderr)
    if not m:
        return None
    h, mnt, s = m.groups()
    return int(h) * 3600 + int(mnt) * 60 + float(s)


def _run(args: Sequence[str], cancel: CancelToken | None, timeout: float = 600.0) -> str:
    proc = subprocess.Popen(
        list(args),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
        creationflags=_NO_WINDOW,
    )
    waited = 0.0
    try:
        while True:
            try:
                _, err = proc.communicate(timeout=0.2)
                break
            except subprocess.TimeoutExpired:
                waited += 0.2
                if (cancel is not None and cancel.cancelled) or waited > timeout:
                    proc.kill()
                    proc.communicate()
                    if cancel is not None and cancel.cancelled:
                        raise Cancelled from None
                    raise FfmpegError(f"ffmpeg timed out after {timeout:.0f}s") from None
    finally:
        if proc.poll() is None:  # pragma: no cover - defensive
            proc.kill()
    return err


def probe_duration(ffmpeg: str, src: Path, cancel: CancelToken | None = None) -> float | None:
    """Read the container duration from ``ffmpeg -i`` (no ffprobe needed)."""
    err = _run([ffmpeg, "-hide_banner", "-i", str(src)], cancel, timeout=60)
    return parse_duration(err)


def _checked(ffmpeg: str, args: list[str], dst: Path, cancel: CancelToken | None) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f".{dst.stem}.part{dst.suffix}")
    try:
        err = _run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", *args, str(tmp)], cancel)
        if not tmp.is_file() or tmp.stat().st_size == 0:
            last = err.strip().splitlines()[-1] if err.strip() else "no output written"
            raise FfmpegError(last)
        tmp.replace(dst)
    finally:
        tmp.unlink(missing_ok=True)


def thumbnail(
    ffmpeg: str,
    src: Path,
    dst: Path,
    *,
    at: float = 0.25,
    width: int = 1280,
    cancel: CancelToken | None = None,
) -> None:
    """One still frame. ``at`` ≤ 1 is a fraction of the duration, > 1 is seconds."""
    seconds = at
    if at <= 1:
        dur = probe_duration(ffmpeg, src, cancel) or 0.0
        seconds = dur * at
    vf = f"scale='min({width},iw)':-2"
    args = ["-ss", f"{seconds:.3f}", "-i", str(src), "-frames:v", "1", "-vf", vf]
    if dst.suffix.lower() in (".jpg", ".jpeg"):
        args += ["-q:v", "3"]
    _checked(ffmpeg, args, dst, cancel)


def gif(
    ffmpeg: str,
    src: Path,
    dst: Path,
    *,
    start: float = 0.0,
    duration: float = 3.0,
    fps: int = 12,
    width: int = 480,
    cancel: CancelToken | None = None,
) -> None:
    """A looping GIF preview with a per-clip palette (two-pass in one filter graph)."""
    if duration <= 0 or fps <= 0 or width <= 0:
        raise ValueError("duration, fps and width must be positive")
    graph = (
        f"fps={fps},scale={width}:-2:flags=lanczos,split[a][b];"
        "[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4"
    )
    args = [
        "-ss",
        f"{start:.3f}",
        "-t",
        f"{duration:.3f}",
        "-i",
        str(src),
        "-filter_complex",
        graph,
        "-loop",
        "0",
    ]
    _checked(ffmpeg, args, dst, cancel)
