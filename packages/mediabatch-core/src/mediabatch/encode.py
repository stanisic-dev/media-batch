"""Write Pillow images in the chosen format, with or without metadata."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import Any

from PIL import Image, features


class Format(StrEnum):
    KEEP = "keep"
    JPEG = "jpeg"
    WEBP = "webp"
    AVIF = "avif"
    PNG = "png"

    @property
    def suffix(self) -> str:
        return {"jpeg": ".jpg", "webp": ".webp", "avif": ".avif", "png": ".png"}.get(self.value, "")


_FROM_SUFFIX = {
    ".jpg": Format.JPEG,
    ".jpeg": Format.JPEG,
    ".webp": Format.WEBP,
    ".avif": Format.AVIF,
    ".png": Format.PNG,
}


def resolve_format(fmt: Format, src: Path) -> Format:
    """``keep`` maps to the source format when Pillow can write it, else to PNG (lossless, safe)."""
    if fmt is not Format.KEEP:
        return fmt
    return _FROM_SUFFIX.get(src.suffix.lower(), Format.PNG)


def avif_available() -> bool:
    return bool(features.check("avif"))


def _flatten(img: Image.Image, background: tuple[int, int, int] = (255, 255, 255)) -> Image.Image:
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        canvas = Image.new("RGB", rgba.size, background)
        canvas.paste(rgba, mask=rgba.getchannel("A"))
        return canvas
    return img.convert("RGB") if img.mode != "RGB" else img


def save(
    img: Image.Image,
    dst: Path,
    fmt: Format,
    *,
    quality: int = 82,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Encode ``img`` to ``dst``.

    ``metadata`` is ``None`` to strip everything (EXIF, ICC, XMP), or a dict with ``exif`` / ``icc_profile``
    bytes to carry over. JPEG has no alpha, so transparent pixels are flattened onto white.
    """
    if fmt is Format.KEEP:
        raise ValueError("resolve Format.KEEP before saving")
    if not 1 <= quality <= 100:
        raise ValueError("quality must be 1..100")
    params: dict[str, Any] = {}
    if metadata:
        for key in ("exif", "icc_profile"):
            if metadata.get(key):
                params[key] = metadata[key]
    out = img
    if fmt is Format.JPEG:
        out = _flatten(img)
        params.update(quality=quality, optimize=True, progressive=True)
        pil_fmt = "JPEG"
    elif fmt is Format.WEBP:
        params.update(quality=quality, method=5)
        pil_fmt = "WEBP"
    elif fmt is Format.AVIF:
        if not avif_available():
            raise RuntimeError("this Pillow build has no AVIF encoder")
        params.update(quality=quality)
        pil_fmt = "AVIF"
    else:
        params.update(optimize=True)
        pil_fmt = "PNG"
    if out.mode not in ("RGB", "RGBA", "L", "LA", "P") or (out.mode == "P" and pil_fmt != "PNG"):
        out = out.convert("RGBA" if "A" in out.getbands() or "transparency" in out.info else "RGB")
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f".{dst.name}.part")
    try:
        out.save(tmp, pil_fmt, **params)
        tmp.replace(dst)
    finally:
        tmp.unlink(missing_ok=True)
