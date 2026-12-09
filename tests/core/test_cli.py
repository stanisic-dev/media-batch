from pathlib import Path

import pytest
from PIL import Image

from mediabatch import cli


def test_cli_end_to_end(make_img, logo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:  # type: ignore[no-untyped-def]
    make_img("a.jpg", size=(800, 600))
    make_img("deep/b.png", size=(800, 600))
    out = tmp_path / "out"
    code = cli.main(
        [
            str(tmp_path / "in"),
            "-o",
            str(out),
            "--preset",
            "ig-square",
            "--format",
            "jpeg",
            "--watermark",
            str(logo),
            "--rename",
            "{n:02}_{stem}",
            "-j",
            "2",
        ]
    )
    assert code == 0
    assert (out / "01_a.jpg").is_file() and (out / "deep" / "02_b.jpg").is_file()
    with Image.open(out / "01_a.jpg") as im:
        assert im.size == (600, 600)
    text = capsys.readouterr().out
    assert "2 ok" in text and "[   2/2]" in text


def test_cli_dry_run_writes_nothing(make_img, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:  # type: ignore[no-untyped-def]
    make_img("a.jpg")
    assert cli.main([str(tmp_path / "in"), "-o", str(tmp_path / "o"), "--size", "300x200", "--dry-run"]) == 0
    assert "a.webp" in capsys.readouterr().out
    assert not (tmp_path / "o").exists()


def test_cli_errors(tmp_path: Path, make_img) -> None:  # type: ignore[no-untyped-def]
    assert cli.main([str(tmp_path / "empty"), "-o", str(tmp_path / "o")]) == 1
    make_img("a.jpg")
    assert cli.main([str(tmp_path / "in"), "-o", str(tmp_path / "o"), "--rename", "{bad}"]) == 2
    with pytest.raises(SystemExit):
        cli.main([str(tmp_path / "in"), "-o", str(tmp_path / "o"), "--size", "wide"])


def test_cli_failed_file_exit_code(tmp_path: Path) -> None:
    (tmp_path / "in").mkdir()
    (tmp_path / "in" / "x.png").write_bytes(b"bad")
    assert cli.main([str(tmp_path / "in"), "-o", str(tmp_path / "o")]) == 1


def test_cli_loads_pipeline_json(make_img, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    from mediabatch.pipeline import Pipeline

    make_img("a.jpg")
    cfg = tmp_path / "p.json"
    cfg.write_text(Pipeline(preset="x-post", rename="post_{stem}").to_json())
    assert cli.main([str(tmp_path / "in"), "-o", str(tmp_path / "o"), "--pipeline", str(cfg)]) == 0
    assert (tmp_path / "o" / "post_a.webp").is_file()
