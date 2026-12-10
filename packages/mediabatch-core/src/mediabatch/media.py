"""Find the files a batch works on and tell images from videos."""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum
from pathlib import Path

_BASE_IMAGE_EXTS = frozenset({".jpg", ".jpeg", ".png", ".webp", ".avif", ".bmp", ".tif", ".tiff", ".gif"})
_HEIF_EXTS = frozenset({".heic", ".heif"})
VIDEO_EXTS = frozenset({".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi"})


def register_heif() -> frozenset[str]:
    """Register Pillow's HEIC/HEIF opener and return the extensions it makes readable, or an empty set.

    Pillow cannot open a HEIC file on its own, so without the optional `heif` extra these extensions stay out of
    discovery instead of collecting files that would fail later in the batch.
    """
    try:
        from pillow_heif import register_heif_opener
    except ImportError:
        return frozenset()
    register_heif_opener()
    return _HEIF_EXTS


IMAGE_EXTS = _BASE_IMAGE_EXTS | register_heif()


class Kind(StrEnum):
    IMAGE = "image"
    VIDEO = "video"


def kind_of(path: Path) -> Kind | None:
    """Return the media kind from the file extension, or ``None`` for anything else."""
    ext = path.suffix.lower()
    if ext in IMAGE_EXTS:
        return Kind.IMAGE
    if ext in VIDEO_EXTS:
        return Kind.VIDEO
    return None


def discover(paths: Iterable[Path], *, recursive: bool = True) -> list[Path]:
    """Expand files and folders into a sorted, de-duplicated list of media files.

    Hidden files and folders (dot-prefixed) are skipped, the way a person dragging a folder expects.
    """
    seen: set[Path] = set()
    out: list[Path] = []

    def add(p: Path) -> None:
        rp = p.resolve()
        if rp not in seen and kind_of(p) is not None:
            seen.add(rp)
            out.append(p)

    for raw in paths:
        p = Path(raw)
        if p.is_file():
            add(p)
        elif p.is_dir():
            walker = p.rglob("*") if recursive else p.glob("*")
            for child in walker:
                rel = child.relative_to(p).parts
                if any(part.startswith(".") for part in rel):
                    continue
                if child.is_file():
                    add(child)
    out.sort(key=lambda q: (str(q.parent).lower(), q.name.lower()))
    return out
