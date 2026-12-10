import sys
import types
from pathlib import Path

import pytest
from PIL import Image

from mediabatch import media
from mediabatch.media import Kind, discover, kind_of


def test_kind_of_by_extension() -> None:
    assert kind_of(Path("a.JPG")) is Kind.IMAGE
    assert kind_of(Path("a.webp")) is Kind.IMAGE
    assert kind_of(Path("clip.MOV")) is Kind.VIDEO
    assert kind_of(Path("notes.txt")) is None


def test_discover_expands_folders_sorted_and_skips_hidden(tmp_path: Path) -> None:
    (tmp_path / "b").mkdir()
    (tmp_path / ".cache").mkdir()
    for p in ["z.png", "A.jpg", "b/c.mp4", "b/readme.md", ".cache/x.png", ".hidden.png"]:
        (tmp_path / p).write_bytes(b"x")
    found = discover([tmp_path])
    assert [p.relative_to(tmp_path).as_posix() for p in found] == ["A.jpg", "z.png", "b/c.mp4"]


def test_discover_non_recursive_and_dedup(tmp_path: Path) -> None:
    (tmp_path / "sub").mkdir()
    (tmp_path / "one.png").write_bytes(b"x")
    (tmp_path / "sub" / "two.png").write_bytes(b"x")
    found = discover([tmp_path, tmp_path / "one.png"], recursive=False)
    assert [p.name for p in found] == ["one.png"]


def test_discover_ignores_missing_paths(tmp_path: Path) -> None:
    assert discover([tmp_path / "nope"]) == []


def test_heic_is_not_an_image_without_the_heif_extra(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "pillow_heif", None)
    assert media.register_heif() == frozenset()


def test_register_heif_adds_the_extensions_and_registers_the_opener(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []

    def register_heif_opener() -> None:
        calls.append(1)

    stub = types.ModuleType("pillow_heif")
    stub.register_heif_opener = register_heif_opener  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pillow_heif", stub)
    assert media.register_heif() == frozenset({".heic", ".heif"})
    assert calls == [1]


def test_heic_input_is_discovered_and_opened(tmp_path: Path) -> None:
    pytest.importorskip("pillow_heif")
    src = tmp_path / "phone.heic"
    Image.new("RGB", (64, 48), (200, 30, 30)).save(src, format="HEIF")
    assert kind_of(src) is Kind.IMAGE
    assert discover([tmp_path]) == [src]
    with Image.open(src) as opened:
        assert opened.size == (64, 48)
