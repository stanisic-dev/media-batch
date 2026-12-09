"""``media-batch-cli``: the same pipeline without a window, for scripts and servers."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .encode import Format
from .imageops import Corner
from .media import discover
from .pipeline import Pipeline, Processor, Status, plan
from .presets import PRESETS, Fit
from .runner import BatchRunner, Event, EventKind


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="media-batch-cli", description=__doc__)
    ap.add_argument("inputs", nargs="+", type=Path, help="files or folders")
    ap.add_argument("-o", "--out", type=Path, required=True, help="output folder")
    ap.add_argument("--preset", choices=sorted(PRESETS), help="social size preset")
    ap.add_argument("--size", help="custom WIDTHxHEIGHT instead of a preset")
    ap.add_argument("--fit", choices=[f.value for f in Fit], default="cover")
    ap.add_argument("--format", choices=[f.value for f in Format], default="webp")
    ap.add_argument("--quality", type=int, default=82)
    ap.add_argument("--watermark", type=Path, help="logo image")
    ap.add_argument("--corner", choices=[c.value for c in Corner], default="bottom-right")
    ap.add_argument("--keep-exif", action="store_true", help="keep EXIF/ICC (stripped by default)")
    ap.add_argument("--remove-bg", action="store_true", help="cut out the subject (needs the rembg extra)")
    ap.add_argument("--rename", default="{stem}", help="pattern, e.g. '{parent}_{n:03}_{preset}'")
    ap.add_argument("--flat", action="store_true", help="do not mirror sub-folders")
    ap.add_argument("--no-thumb", action="store_true", help="no video thumbnails")
    ap.add_argument("--gif", action="store_true", help="GIF preview for videos")
    ap.add_argument("--pipeline", type=Path, help="load settings from a saved pipeline JSON")
    ap.add_argument("-j", "--workers", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true", help="print the plan, write nothing")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return ap


def pipeline_from_args(a: argparse.Namespace) -> Pipeline:
    if a.pipeline:
        return Pipeline.from_json(a.pipeline.read_text(encoding="utf-8"))
    width = height = None
    if a.size:
        try:
            w, h = a.size.lower().split("x")
            width, height = int(w), int(h)
        except ValueError:
            raise SystemExit(f"--size must look like 1200x630, got {a.size!r}") from None
    p = Pipeline(
        preset=a.preset,
        width=width,
        height=height,
        fit=Fit(a.fit),
        format=Format(a.format),
        quality=a.quality,
        watermark=str(a.watermark) if a.watermark else None,
        watermark_corner=Corner(a.corner),
        strip_exif=not a.keep_exif,
        remove_background=a.remove_bg,
        rename=a.rename,
        keep_tree=not a.flat,
        video_thumbnail=not a.no_thumb,
        video_gif=a.gif,
    )
    p.validate()
    return p


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    try:
        pipeline = pipeline_from_args(a)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    files = discover(a.inputs)
    if not files:
        print("no images or videos found", file=sys.stderr)
        return 1
    tasks = plan(files, pipeline, a.out)
    if a.dry_run:
        for t in tasks:
            outs = ", ".join(str(o.path) for o in t.outputs) or f"skip ({t.skip_reason})"
            print(f"{t.src} -> {outs}")
        return 0

    def report(e: Event) -> None:
        if e.kind is EventKind.FINISHED and e.result is not None:
            mark = {Status.OK: "ok  ", Status.SKIPPED: "skip", Status.FAILED: "FAIL"}.get(
                e.result.status, "stop"
            )
            print(f"[{e.done:>4}/{e.total}] {mark} {e.task.src.name}: {e.result.message}", flush=True)

    runner = BatchRunner(Processor(pipeline), tasks, workers=a.workers or None, on_event=report)
    try:
        summary = runner.run()
    except KeyboardInterrupt:  # pragma: no cover - interactive
        runner.cancel()
        return 130
    print(
        f"done in {summary.seconds:.1f}s: {summary.ok} ok, {summary.skipped} skipped, "
        f"{summary.failed} failed · {summary.bytes_in / 1e6:.1f} MB → {summary.bytes_out / 1e6:.1f} MB"
    )
    return 1 if summary.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
