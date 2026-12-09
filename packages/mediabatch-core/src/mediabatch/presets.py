"""Output sizes for the places people actually post to."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Fit(StrEnum):
    COVER = "cover"  # fill the frame, crop the overflow (centre)
    CONTAIN = "contain"  # whole picture inside the frame, no crop, no padding
    PAD = "pad"  # whole picture centred on a filled canvas of exactly the frame size


@dataclass(frozen=True, slots=True)
class Preset:
    key: str
    label: str
    width: int
    height: int
    fit: Fit = Fit.COVER

    @property
    def ratio(self) -> float:
        return self.width / self.height


PRESETS: dict[str, Preset] = {
    p.key: p
    for p in (
        Preset("ig-square", "Instagram post 1:1", 1080, 1080),
        Preset("ig-portrait", "Instagram portrait 4:5", 1080, 1350),
        Preset("story", "Story / Reel 9:16", 1080, 1920),
        Preset("x-post", "X post 16:9", 1600, 900),
        Preset("linkedin", "LinkedIn link 1.91:1", 1200, 627),
        Preset("og-image", "Open Graph 1200×630", 1200, 630),
        Preset("yt-thumb", "YouTube thumbnail", 1280, 720),
        Preset("web-hd", "Web HD, longest side 1920", 1920, 1920, Fit.CONTAIN),
    )
}


def get_preset(key: str) -> Preset:
    try:
        return PRESETS[key]
    except KeyError:
        known = ", ".join(sorted(PRESETS))
        raise ValueError(f"unknown preset {key!r} (known: {known})") from None
