"""Optional background removal with rembg, imported only when a pipeline asks for it."""

from __future__ import annotations

import importlib.util
import threading
from typing import Any

from PIL import Image

_lock = threading.Lock()
_session: Any = None


def available() -> bool:
    """True when the ``rembg`` extra is installed. Does not import it (that loads onnxruntime)."""
    return importlib.util.find_spec("rembg") is not None


def remove_background(img: Image.Image, model: str = "u2net") -> Image.Image:
    """Cut the subject out. The model is downloaded and loaded once, on first use, then shared."""
    global _session
    if not available():
        raise RuntimeError(
            "background removal needs the optional extra: pip install 'mediabatch-core[rembg]'"
        )
    import rembg

    with _lock:
        if _session is None:
            _session = rembg.new_session(model)
        session = _session
    out = rembg.remove(img.convert("RGBA"), session=session)
    if not isinstance(out, Image.Image):  # pragma: no cover - rembg returns bytes for bytes input only
        raise RuntimeError("unexpected rembg result")
    return out
