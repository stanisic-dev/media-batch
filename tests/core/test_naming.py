from datetime import date
from pathlib import Path

import pytest

from mediabatch.naming import NameContext, NameReserver, render, sanitize, validate_pattern


def ctx(**kw: object) -> NameContext:
    base = {
        "src": Path("/photos/trip/IMG 001.jpg"),
        "index": 7,
        "preset": "ig-square",
        "width": 1080,
        "height": 1080,
        "day": date(2026, 5, 4),
    }
    base.update(kw)
    return NameContext(**base)  # type: ignore[arg-type]


def test_render_all_tokens() -> None:
    out = render("{parent}_{n:03}_{stem}_{preset}_{w}x{h}_{date}_{ext}", ctx())
    assert out == "trip_007_IMG 001_ig-square_1080x1080_2026-05-04_jpg"


@pytest.mark.parametrize("bad", ["", "  ", "{nope}", "{stem", "{stem}}{"])
def test_validate_rejects(bad: str) -> None:
    with pytest.raises(ValueError):
        validate_pattern(bad)


def test_sanitize_windows_rules() -> None:
    assert sanitize('a<b>:c"d/e\\f|g?h*') == "a-b-c-d-e-f-g-h-"
    assert sanitize("CON") == "_CON"
    assert sanitize(" ..") == "file"
    assert len(sanitize("x" * 500)) == 180


def test_render_sanitizes_values() -> None:
    assert render("{stem}", ctx(src=Path("/a/b:c?.png"))) == "b-c-"


def test_reserver_avoids_disk_and_batch_collisions(tmp_path: Path) -> None:
    (tmp_path / "pic.webp").write_bytes(b"x")
    r = NameReserver()
    a = r.reserve(tmp_path, "pic", ".webp")
    b = r.reserve(tmp_path, "pic", ".webp")
    c = r.reserve(tmp_path / "sub", "pic", ".webp")
    assert (a.name, b.name, c.name) == ("pic-2.webp", "pic-3.webp", "pic.webp")


def test_reserver_is_case_insensitive(tmp_path: Path) -> None:
    r = NameReserver()
    assert r.reserve(tmp_path, "Pic", ".png").name == "Pic.png"
    assert r.reserve(tmp_path, "pic", ".png").name == "pic-2.png"
