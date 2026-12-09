"""Pure image operations on Pillow images. No files, no threads."""

from __future__ import annotations

from enum import StrEnum

from PIL import Image, ImageOps

from .presets import Fit

_RESAMPLE = Image.Resampling.LANCZOS


class Corner(StrEnum):
    TOP_LEFT = "top-left"
    TOP_RIGHT = "top-right"
    BOTTOM_LEFT = "bottom-left"
    BOTTOM_RIGHT = "bottom-right"
    CENTER = "center"


def upright(img: Image.Image) -> Image.Image:
    """Apply the EXIF orientation so a phone photo is not sideways after metadata is stripped."""
    return ImageOps.exif_transpose(img)


def resize(
    img: Image.Image,
    width: int,
    height: int,
    fit: Fit = Fit.COVER,
    *,
    upscale: bool = False,
    pad_color: tuple[int, int, int, int] = (0, 0, 0, 0),
) -> Image.Image:
    """Resize into a ``width`` × ``height`` frame.

    ``cover`` fills the frame and crops from the centre, ``contain`` fits inside it, ``pad`` fits inside and
    centres on a canvas of exactly the frame size. Without ``upscale`` a small picture is never blown up:
    ``cover`` then crops to the target ratio at the source resolution.
    """
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive")
    sw, sh = img.size
    if fit is Fit.COVER:
        scale = max(width / sw, height / sh)
        if not upscale and scale > 1:
            # keep resolution, only fix the aspect ratio
            ratio = width / height
            cw, ch = (sw, round(sw / ratio)) if sw / sh < ratio else (round(sh * ratio), sh)
            cw, ch = min(cw, sw), min(ch, sh)
            left, top = (sw - cw) // 2, (sh - ch) // 2
            return img.crop((left, top, left + cw, top + ch))
        return ImageOps.fit(img, (width, height), method=_RESAMPLE, centering=(0.5, 0.5))
    scale = min(width / sw, height / sh)
    if not upscale:
        scale = min(scale, 1.0)
    new = (max(1, round(sw * scale)), max(1, round(sh * scale)))
    out = img.resize(new, _RESAMPLE) if new != img.size else img.copy()
    if fit is Fit.CONTAIN:
        return out
    mode = "RGBA" if pad_color[3] < 255 or out.mode in ("RGBA", "LA", "P") else "RGB"
    canvas = Image.new(mode, (width, height), pad_color if mode == "RGBA" else pad_color[:3])
    canvas.paste(
        out, ((width - out.width) // 2, (height - out.height) // 2), out if out.mode == "RGBA" else None
    )
    return canvas


def watermark(
    img: Image.Image,
    logo: Image.Image,
    *,
    corner: Corner = Corner.BOTTOM_RIGHT,
    scale: float = 0.18,
    opacity: float = 0.85,
    margin: float = 0.03,
) -> Image.Image:
    """Overlay ``logo`` with its width at ``scale`` of the image width (the shorter side for tall images)."""
    if not 0 < scale <= 1:
        raise ValueError("scale must be in (0, 1]")
    if not 0 <= opacity <= 1:
        raise ValueError("opacity must be in [0, 1]")
    base = img.convert("RGBA")
    side = min(base.width, base.height)
    target_w = max(1, round(side * scale))
    mark = logo.convert("RGBA")
    target_h = max(1, round(mark.height * target_w / mark.width))
    mark = mark.resize((target_w, target_h), _RESAMPLE)
    if opacity < 1:
        alpha = mark.getchannel("A").point(lambda a: round(a * opacity))
        mark.putalpha(alpha)
    pad = round(side * margin)
    x = {
        Corner.TOP_LEFT: pad,
        Corner.BOTTOM_LEFT: pad,
        Corner.TOP_RIGHT: base.width - target_w - pad,
        Corner.BOTTOM_RIGHT: base.width - target_w - pad,
        Corner.CENTER: (base.width - target_w) // 2,
    }[corner]
    y = {
        Corner.TOP_LEFT: pad,
        Corner.TOP_RIGHT: pad,
        Corner.BOTTOM_LEFT: base.height - target_h - pad,
        Corner.BOTTOM_RIGHT: base.height - target_h - pad,
        Corner.CENTER: (base.height - target_h) // 2,
    }[corner]
    base.alpha_composite(mark, (max(0, x), max(0, y)))
    return base if img.mode in ("RGBA", "LA", "P") else base.convert("RGB")
