from pathlib import Path

import pytest
from PIL import Image

from mediabatch.encode import Format, avif_available, resolve_format, save


@pytest.mark.parametrize(
    ("src", "want"),
    [
        ("a.jpg", Format.JPEG),
        ("a.JPEG", Format.JPEG),
        ("a.webp", Format.WEBP),
        ("a.png", Format.PNG),
        ("a.tif", Format.PNG),
        ("a.bmp", Format.PNG),
        ("a.avif", Format.AVIF),
    ],
)
def test_keep_resolves_to_source_or_png(src: str, want: Format) -> None:
    assert resolve_format(Format.KEEP, Path(src)) is want
    assert resolve_format(Format.WEBP, Path(src)) is Format.WEBP


def test_suffixes() -> None:
    assert [f.suffix for f in Format] == ["", ".jpg", ".webp", ".avif", ".png"]


@pytest.mark.parametrize("fmt", [Format.JPEG, Format.WEBP, Format.PNG, Format.AVIF])
def test_save_each_format(tmp_path: Path, fmt: Format) -> None:
    if fmt is Format.AVIF and not avif_available():
        pytest.skip("no AVIF in this Pillow")
    dst = tmp_path / "deep" / f"out{fmt.suffix}"
    save(Image.new("RGBA", (64, 48), (200, 10, 10, 120)), dst, fmt, quality=70)
    with Image.open(dst) as back:
        assert back.size == (64, 48)
        assert back.format == {"jpeg": "JPEG", "webp": "WEBP", "png": "PNG", "avif": "AVIF"}[fmt.value]
    assert not list(dst.parent.glob(".*.part"))


def test_jpeg_flattens_alpha_onto_white(tmp_path: Path) -> None:
    dst = tmp_path / "a.jpg"
    save(Image.new("RGBA", (8, 8), (0, 0, 0, 0)), dst, Format.JPEG)
    with Image.open(dst) as back:
        assert back.mode == "RGB"
        assert min(back.getpixel((4, 4))) > 245  # type: ignore[arg-type]


def test_metadata_is_written_only_when_given(tmp_path: Path) -> None:
    exif = Image.Exif()
    exif[0x010F] = "TestCam"
    im = Image.new("RGB", (8, 8))
    save(im, tmp_path / "keep.jpg", Format.JPEG, metadata={"exif": exif.tobytes()})
    save(im, tmp_path / "strip.jpg", Format.JPEG, metadata=None)
    with Image.open(tmp_path / "keep.jpg") as k, Image.open(tmp_path / "strip.jpg") as s:
        assert k.getexif().get(0x010F) == "TestCam"
        assert len(s.getexif()) == 0


def test_save_converts_unusual_modes(tmp_path: Path) -> None:
    save(Image.new("CMYK", (8, 8)), tmp_path / "c.webp", Format.WEBP)
    save(Image.new("P", (8, 8)), tmp_path / "p.webp", Format.WEBP)
    assert (tmp_path / "c.webp").stat().st_size > 0


@pytest.mark.parametrize(("fmt", "q"), [(Format.KEEP, 80), (Format.JPEG, 0), (Format.JPEG, 101)])
def test_save_rejects(tmp_path: Path, fmt: Format, q: int) -> None:
    with pytest.raises(ValueError):
        save(Image.new("RGB", (8, 8)), tmp_path / "x.jpg", fmt, quality=q)


def test_avif_missing_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import mediabatch.encode as enc

    monkeypatch.setattr(enc, "avif_available", lambda: False)
    with pytest.raises(RuntimeError, match="AVIF"):
        save(Image.new("RGB", (8, 8)), tmp_path / "x.avif", Format.AVIF)
