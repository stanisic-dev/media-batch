"""What a batch does to each file: the pipeline settings, the plan and the per-file worker."""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass, field, fields
from datetime import date
from enum import Enum, StrEnum
from pathlib import Path
from typing import Any

from PIL import Image

from . import background, imageops, video
from .cancel import Cancelled, CancelToken
from .encode import Format, resolve_format, save
from .imageops import Corner
from .media import Kind, kind_of
from .naming import DEFAULT_PATTERN, NameContext, NameReserver, render, validate_pattern
from .presets import Fit, get_preset


class Status(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    OK = "ok"
    SKIPPED = "skipped"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(slots=True)
class Pipeline:
    """Everything the user picked. Serialisable to JSON so a pipeline can be saved and shared."""

    preset: str | None = None  # key from presets.PRESETS
    width: int | None = None  # custom frame, used when preset is None
    height: int | None = None
    fit: Fit = Fit.COVER
    upscale: bool = False
    format: Format = Format.WEBP
    quality: int = 82
    watermark: str | None = None  # path to a logo (PNG with alpha works best)
    watermark_corner: Corner = Corner.BOTTOM_RIGHT
    watermark_scale: float = 0.18
    watermark_opacity: float = 0.85
    strip_exif: bool = True
    remove_background: bool = False
    rename: str = DEFAULT_PATTERN
    keep_tree: bool = True
    video_thumbnail: bool = True
    thumbnail_at: float = 0.25
    thumbnail_format: Format = Format.JPEG
    video_gif: bool = False
    gif_start: float = 0.0
    gif_duration: float = 3.0
    gif_fps: int = 12
    gif_width: int = 480

    def validate(self) -> None:
        if self.preset is not None:
            get_preset(self.preset)
        elif (self.width is None) != (self.height is None):
            raise ValueError("a custom size needs both width and height")
        elif self.width is not None and self.height is not None and (self.width <= 0 or self.height <= 0):
            raise ValueError("custom width and height must be positive")
        if not 1 <= self.quality <= 100:
            raise ValueError("quality must be 1..100")
        if self.thumbnail_format not in (Format.JPEG, Format.WEBP, Format.PNG):
            raise ValueError("thumbnails are JPEG, WebP or PNG")
        if self.watermark is not None and not Path(self.watermark).is_file():
            raise ValueError(f"watermark logo not found: {self.watermark}")
        validate_pattern(self.rename)

    @property
    def frame(self) -> tuple[int, int, Fit] | None:
        if self.preset is not None:
            p = get_preset(self.preset)
            return p.width, p.height, p.fit
        if self.width and self.height:
            return self.width, self.height, self.fit
        return None

    def to_json(self) -> str:
        data = {k: (v.value if isinstance(v, Enum) else v) for k, v in asdict(self).items()}
        return json.dumps(data, indent=2, sort_keys=True)

    @classmethod
    def from_json(cls, text: str) -> Pipeline:
        raw: dict[str, Any] = json.loads(text)
        known = {f.name: f for f in fields(cls)}
        unknown = sorted(set(raw) - set(known))
        if unknown:
            raise ValueError(f"unknown pipeline fields: {', '.join(unknown)}")
        enums: dict[str, type[Enum]] = {
            "fit": Fit,
            "format": Format,
            "watermark_corner": Corner,
            "thumbnail_format": Format,
        }
        kwargs: dict[str, Any] = {k: (enums[k](v) if k in enums else v) for k, v in raw.items()}
        p = cls(**kwargs)
        p.validate()
        return p


@dataclass(frozen=True, slots=True)
class Output:
    role: str  # "image" | "thumbnail" | "gif"
    path: Path


@dataclass(slots=True)
class Task:
    index: int  # 1-based
    src: Path
    kind: Kind
    outputs: list[Output] = field(default_factory=list)
    skip_reason: str = ""


@dataclass(slots=True)
class FileResult:
    task: Task
    status: Status
    message: str = ""
    seconds: float = 0.0
    bytes_in: int = 0
    bytes_out: int = 0
    log: list[str] = field(default_factory=list)


def _base_for(files: list[Path]) -> Path | None:
    parents = [str(f.resolve().parent) for f in files]
    if not parents:
        return None
    try:
        return Path(os.path.commonpath(parents))
    except ValueError:  # different drives on Windows
        return None


def plan(files: list[Path], pipeline: Pipeline, out_dir: Path, *, today: date | None = None) -> list[Task]:
    """Turn input files into tasks with final, collision-free output paths. Nothing is written."""
    pipeline.validate()
    reserver = NameReserver()
    base = _base_for(files) if pipeline.keep_tree else None
    frame = pipeline.frame
    tasks: list[Task] = []
    for i, src in enumerate(files, start=1):
        kind = kind_of(src)
        if kind is None:
            continue
        folder = out_dir
        if base is not None:
            rel = src.resolve().parent.relative_to(base)
            folder = out_dir / rel
        ctx = NameContext(
            src=src,
            index=i,
            preset=pipeline.preset or (f"{frame[0]}x{frame[1]}" if frame else "orig"),
            width=frame[0] if frame else 0,
            height=frame[1] if frame else 0,
            day=today,
        )
        stem = render(pipeline.rename, ctx)
        task = Task(index=i, src=src, kind=kind)
        if kind is Kind.IMAGE:
            fmt = resolve_format(pipeline.format, src)
            if pipeline.remove_background and fmt is Format.JPEG:
                fmt = Format.PNG  # a cut-out needs alpha
            task.outputs.append(Output("image", reserver.reserve(folder, stem, fmt.suffix)))
        else:
            if pipeline.video_thumbnail:
                suffix = pipeline.thumbnail_format.suffix
                task.outputs.append(Output("thumbnail", reserver.reserve(folder, f"{stem}-thumb", suffix)))
            if pipeline.video_gif:
                task.outputs.append(Output("gif", reserver.reserve(folder, f"{stem}-preview", ".gif")))
            if not task.outputs:
                task.skip_reason = "video, but no video step is on"
        tasks.append(task)
    return tasks


class Processor:
    """Runs one task. Shared, read-only state (logo, ffmpeg path) is prepared once per batch."""

    def __init__(self, pipeline: Pipeline, *, ffmpeg: str | None = None) -> None:
        pipeline.validate()
        self.pipeline = pipeline
        self.ffmpeg = ffmpeg if ffmpeg is not None else video.find_ffmpeg()
        self._logo: Image.Image | None = None
        if pipeline.watermark:
            with Image.open(pipeline.watermark) as logo:
                self._logo = logo.convert("RGBA")
        if pipeline.remove_background and not background.available():
            raise RuntimeError(
                "background removal needs the optional extra: pip install 'mediabatch-core[rembg]'"
            )

    def process(self, task: Task, cancel: CancelToken | None = None) -> FileResult:
        cancel = cancel or CancelToken()
        res = FileResult(task=task, status=Status.RUNNING)
        t0 = time.perf_counter()
        try:
            res.bytes_in = task.src.stat().st_size
            if task.skip_reason:
                res.status, res.message = Status.SKIPPED, task.skip_reason
                return res
            cancel.check()
            if task.kind is Kind.IMAGE:
                self._image(task, cancel, res)
            else:
                self._video(task, cancel, res)
            res.bytes_out = sum(o.path.stat().st_size for o in task.outputs if o.path.exists())
            res.status = Status.OK
            names = ", ".join(o.path.name for o in task.outputs)
            res.message = f"wrote {names}"
        except Cancelled:
            # every write goes through a temp file + rename, so a cancelled file never leaves a half output
            res.status, res.message = Status.CANCELLED, "cancelled"
        except Exception as exc:  # one bad file never stops the batch
            res.status, res.message = Status.FAILED, f"{type(exc).__name__}: {exc}"
            res.log.append(f"error: {res.message}")
        finally:
            res.seconds = time.perf_counter() - t0
        return res

    def _image(self, task: Task, cancel: CancelToken, res: FileResult) -> None:
        p = self.pipeline
        out = task.outputs[0]
        with Image.open(task.src) as opened:
            opened.load()
            meta = None if p.strip_exif else {k: opened.info.get(k) for k in ("exif", "icc_profile")}
            img: Image.Image = imageops.upright(opened)
            res.log.append(f"opened {img.width}×{img.height} {opened.format or ''}".rstrip())
        if p.strip_exif:
            res.log.append("metadata stripped (EXIF, GPS, ICC)")
        elif meta is not None and isinstance(raw_exif := meta.get("exif"), bytes):
            # orientation was applied to the pixels; drop the tag so viewers do not rotate twice
            exif = Image.Exif()
            exif.load(raw_exif)
            exif.pop(0x0112, None)
            meta["exif"] = exif.tobytes()
        cancel.check()
        if p.remove_background:
            img = background.remove_background(img)
            res.log.append("background removed")
            cancel.check()
        frame = p.frame
        if frame is not None:
            w, h, fit = frame
            img = imageops.resize(img, w, h, fit, upscale=p.upscale)
            res.log.append(f"resized to {img.width}×{img.height} ({fit.value})")
            cancel.check()
        if self._logo is not None:
            img = imageops.watermark(
                img,
                self._logo,
                corner=p.watermark_corner,
                scale=p.watermark_scale,
                opacity=p.watermark_opacity,
            )
            res.log.append(f"watermark {p.watermark_corner.value}")
            cancel.check()
        fmt = Format(out.path.suffix.lstrip(".").replace("jpg", "jpeg"))
        save(img, out.path, fmt, quality=p.quality, metadata=meta)
        res.log.append(f"saved {fmt.value} q{p.quality} → {out.path.name}")

    def _video(self, task: Task, cancel: CancelToken, res: FileResult) -> None:
        if self.ffmpeg is None:
            raise RuntimeError("ffmpeg not found: install it or set MEDIABATCH_FFMPEG")
        p = self.pipeline
        for out in task.outputs:
            cancel.check()
            if out.role == "thumbnail":
                width = p.frame[0] if p.frame else 1280
                video.thumbnail(
                    self.ffmpeg, task.src, out.path, at=p.thumbnail_at, width=width, cancel=cancel
                )
                res.log.append(f"thumbnail at {p.thumbnail_at:g} → {out.path.name}")
            else:
                video.gif(
                    self.ffmpeg,
                    task.src,
                    out.path,
                    start=p.gif_start,
                    duration=p.gif_duration,
                    fps=p.gif_fps,
                    width=p.gif_width,
                    cancel=cancel,
                )
                res.log.append(f"gif {p.gif_duration:g}s @ {p.gif_fps} fps → {out.path.name}")
