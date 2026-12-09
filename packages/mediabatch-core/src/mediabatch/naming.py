"""Output file names from a pattern such as ``{stem}_{preset}_{n:03}``."""

from __future__ import annotations

import re
import string
from dataclasses import dataclass
from datetime import date
from pathlib import Path

DEFAULT_PATTERN = "{stem}"
TOKENS = ("stem", "n", "preset", "w", "h", "date", "parent", "ext")
_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')
_RESERVED = frozenset(
    {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
)


@dataclass(frozen=True, slots=True)
class NameContext:
    src: Path
    index: int  # 1-based position in the batch
    preset: str = ""
    width: int = 0
    height: int = 0
    day: date | None = None


def validate_pattern(pattern: str) -> None:
    """Raise ``ValueError`` when the pattern has an unknown token or broken braces."""
    if not pattern.strip():
        raise ValueError("pattern is empty")
    try:
        fields = [f for _, f, _, _ in string.Formatter().parse(pattern) if f is not None]
    except ValueError as exc:
        raise ValueError(f"broken pattern: {exc}") from None
    for f in fields:
        name = f.split("!")[0].split(".")[0].split("[")[0]
        if name not in TOKENS:
            raise ValueError(f"unknown token {{{name}}} (use {', '.join('{' + t + '}' for t in TOKENS)})")


def sanitize(name: str) -> str:
    """Make a string safe as a file name on Windows, macOS and Linux."""
    cleaned = _BAD.sub("-", name).strip(" .")
    cleaned = re.sub(r"-{2,}", "-", cleaned)
    if not cleaned:
        cleaned = "file"
    if cleaned.upper() in _RESERVED:
        cleaned = f"_{cleaned}"
    return cleaned[:180]


def render(pattern: str, ctx: NameContext) -> str:
    """Render a pattern into a file stem (no extension)."""
    validate_pattern(pattern)
    day = ctx.day or date.today()
    text = pattern.format(
        stem=ctx.src.stem,
        n=ctx.index,
        preset=ctx.preset,
        w=ctx.width,
        h=ctx.height,
        date=day.isoformat(),
        parent=ctx.src.parent.name,
        ext=ctx.src.suffix.lstrip(".").lower(),
    )
    return sanitize(text)


class NameReserver:
    """Hands out output paths that never collide, neither with files on disk nor with each other."""

    def __init__(self) -> None:
        self._taken: set[str] = set()

    def reserve(self, folder: Path, stem: str, suffix: str) -> Path:
        candidate = folder / f"{stem}{suffix}"
        i = 2
        while str(candidate).lower() in self._taken or candidate.exists():
            candidate = folder / f"{stem}-{i}{suffix}"
            i += 1
        self._taken.add(str(candidate).lower())
        return candidate
