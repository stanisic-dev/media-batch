import pytest
from PIL import Image

from mediabatch.imageops import Corner, resize, upright, watermark
from mediabatch.presets import Fit


def img(w: int = 400, h: int = 300, mode: str = "RGB") -> Image.Image:
    return Image.new(mode, (w, h), (10, 20, 30) if mode == "RGB" else (10, 20, 30, 255))


def test_cover_fills_exact_frame() -> None:
    assert resize(img(4000, 3000), 1080, 1080, Fit.COVER).size == (1080, 1080)


def test_cover_without_upscale_only_crops_to_ratio() -> None:
    out = resize(img(400, 300), 1080, 1080, Fit.COVER)
    assert out.size == (300, 300)
    tall = resize(img(300, 600), 1600, 900, Fit.COVER)
    assert tall.size == (300, 169)


def test_cover_with_upscale() -> None:
    assert resize(img(400, 300), 1080, 1080, Fit.COVER, upscale=True).size == (1080, 1080)


def test_contain_keeps_ratio_and_never_upscales_by_default() -> None:
    assert resize(img(4000, 2000), 1920, 1920, Fit.CONTAIN).size == (1920, 960)
    assert resize(img(400, 200), 1920, 1920, Fit.CONTAIN).size == (400, 200)
    assert resize(img(400, 200), 1920, 1920, Fit.CONTAIN, upscale=True).size == (1920, 960)


def test_pad_centres_on_exact_canvas() -> None:
    out = resize(img(400, 200), 300, 300, Fit.PAD, pad_color=(255, 0, 0, 255))
    assert out.size == (300, 300)
    assert out.mode == "RGB"
    assert out.getpixel((150, 10)) == (255, 0, 0)  # padding band
    assert out.getpixel((150, 150)) == (10, 20, 30)  # picture
    transparent = resize(img(400, 200, "RGBA"), 300, 300, Fit.PAD)
    assert transparent.mode == "RGBA" and transparent.getpixel((150, 5))[3] == 0


def test_resize_rejects_bad_frame() -> None:
    with pytest.raises(ValueError):
        resize(img(), 0, 10)


def test_cover_crops_from_centre() -> None:
    base = Image.new("RGB", (300, 100), (0, 0, 0))
    base.paste((255, 255, 255), (100, 0, 200, 100))  # white middle third
    out = resize(base, 100, 100, Fit.COVER)
    assert out.getpixel((50, 50)) == (255, 255, 255)


@pytest.mark.parametrize(
    ("corner", "probe"),
    [
        (Corner.TOP_LEFT, (25, 20)),
        (Corner.TOP_RIGHT, (370, 20)),
        (Corner.BOTTOM_LEFT, (25, 285)),
        (Corner.BOTTOM_RIGHT, (370, 285)),
        (Corner.CENTER, (200, 150)),
    ],
)
def test_watermark_lands_in_corner(corner: Corner, probe: tuple[int, int]) -> None:
    logo = Image.new("RGBA", (100, 40), (255, 255, 255, 255))
    out = watermark(img(), logo, corner=corner, scale=0.2, opacity=1.0, margin=0.03)
    assert out.mode == "RGB"
    assert out.getpixel(probe) == (255, 255, 255)
    assert out.getpixel((200, 80)) == (10, 20, 30) or corner is Corner.CENTER


def test_watermark_opacity_blends() -> None:
    logo = Image.new("RGBA", (100, 100), (255, 255, 255, 255))
    out = watermark(img(), logo, corner=Corner.CENTER, scale=0.5, opacity=0.5)
    r, _, _ = out.getpixel((200, 150))  # type: ignore[misc]
    assert 120 < r < 140


def test_watermark_keeps_alpha_for_rgba_input() -> None:
    out = watermark(img(mode="RGBA"), Image.new("RGBA", (10, 10), (255, 0, 0, 255)))
    assert out.mode == "RGBA"


@pytest.mark.parametrize(("scale", "opacity"), [(0, 0.5), (1.5, 0.5), (0.2, -0.1), (0.2, 1.1)])
def test_watermark_validates(scale: float, opacity: float) -> None:
    with pytest.raises(ValueError):
        watermark(img(), Image.new("RGBA", (10, 10)), scale=scale, opacity=opacity)


def test_upright_applies_orientation() -> None:
    im = img(400, 300)
    exif = Image.Exif()
    exif[0x0112] = 6
    im.info["exif"] = exif.tobytes()
    im.getexif()[0x0112] = 6
    assert upright(im).size == (300, 400)
