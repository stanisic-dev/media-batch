from pathlib import Path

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
