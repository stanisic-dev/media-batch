import json
from datetime import date
from pathlib import Path

import pytest
from PIL import Image

from mediabatch.cancel import CancelToken
from mediabatch.encode import Format
from mediabatch.imageops import Corner
from mediabatch.media import Kind
from mediabatch.pipeline import Pipeline, Processor, Status, Task, plan
from mediabatch.presets import Fit


def test_pipeline_json_round_trip(logo: Path) -> None:
    p = Pipeline(preset="story", format=Format.AVIF, watermark=str(logo), watermark_corner=Corner.TOP_LEFT)
    back = Pipeline.from_json(p.to_json())
    assert back == p
    assert json.loads(p.to_json())["format"] == "avif"


def test_pipeline_json_rejects_unknown_field() -> None:
    with pytest.raises(ValueError, match="bogus"):
        Pipeline.from_json('{"bogus": 1}')


@pytest.mark.parametrize(
    "kw",
    [
        {"preset": "nope"},
        {"width": 100},
        {"width": -1, "height": 10},
        {"quality": 0},
        {"thumbnail_format": Format.AVIF},
        {"watermark": "/does/not/exist.png"},
        {"rename": "{oops}"},
    ],
)
def test_pipeline_validate(kw: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        Pipeline(**kw).validate()  # type: ignore[arg-type]


def test_frame() -> None:
    assert Pipeline().frame is None
    assert Pipeline(preset="x-post").frame == (1600, 900, Fit.COVER)
    assert Pipeline(width=10, height=20, fit=Fit.PAD).frame == (10, 20, Fit.PAD)


def test_plan_names_and_tree(make_img, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    a = make_img("a.jpg")
    b = make_img("sub/b.png")
    clip = tmp_path / "in" / "sub" / "c.mp4"
    clip.write_bytes(b"x")
    junk = tmp_path / "in" / "notes.txt"
    junk.write_text("x")
    out = tmp_path / "out"
    p = Pipeline(preset="ig-square", rename="{n:02}_{stem}_{preset}", video_gif=True)
    tasks = plan([a, b, clip, junk], p, out, today=date(2026, 1, 2))
    assert [t.kind for t in tasks] == [Kind.IMAGE, Kind.IMAGE, Kind.VIDEO]
    assert tasks[0].outputs[0].path == out / "01_a_ig-square.webp"
    assert tasks[1].outputs[0].path == out / "sub" / "02_b_ig-square.webp"
    assert [o.path.name for o in tasks[2].outputs] == [
        "03_c_ig-square-thumb.jpg",
        "03_c_ig-square-preview.gif",
    ]


def test_plan_flat_dedups_same_names(make_img, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    a = make_img("x/pic.jpg")
    b = make_img("y/pic.jpg")
    tasks = plan([a, b], Pipeline(keep_tree=False, format=Format.KEEP), tmp_path / "out")
    assert [t.outputs[0].path.name for t in tasks] == ["pic.jpg", "pic-2.jpg"]


def test_plan_video_without_steps_is_skipped(tmp_path: Path) -> None:
    clip = tmp_path / "c.mov"
    clip.write_bytes(b"x")
    (t,) = plan([clip], Pipeline(video_thumbnail=False), tmp_path / "o")
    assert t.outputs == [] and "no video step" in t.skip_reason
    res = Processor(Pipeline(video_thumbnail=False)).process(t)
    assert res.status is Status.SKIPPED


def test_plan_custom_size_and_bg_forces_alpha_format(make_img, tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    a = make_img("a.jpg")
    (t,) = plan(
        [a],
        Pipeline(width=300, height=200, format=Format.JPEG, remove_background=True, rename="{stem}_{preset}"),
        tmp_path / "o",
    )
    assert t.outputs[0].path.name == "a_300x200.png"


def test_process_image_full_pipeline(make_img, logo: Path, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    src = make_img("p.jpg", size=(2000, 1500), exif=True)
    p = Pipeline(preset="ig-portrait", upscale=True, format=Format.WEBP, quality=70, watermark=str(logo))
    (task,) = plan([src], p, tmp_path / "out")
    res = Processor(p).process(task)
    assert res.status is Status.OK, res.message
    with Image.open(task.outputs[0].path) as out:
        assert out.size == (1080, 1350)
        assert len(out.getexif()) == 0
    assert res.bytes_in > 0 and res.bytes_out > 0
    assert any("watermark" in line for line in res.log)
    assert any("metadata stripped" in line for line in res.log)


def test_process_keeps_exif_but_drops_orientation(make_img, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    src = make_img("p.jpg", size=(400, 300), exif=True)
    p = Pipeline(format=Format.JPEG, strip_exif=False)
    (task,) = plan([src], p, tmp_path / "out")
    assert Processor(p).process(task).status is Status.OK
    with Image.open(task.outputs[0].path) as out:
        assert out.size == (300, 400)  # rotated into the pixels
        exif = out.getexif()
        assert exif.get(0x010F) == "TestCam"
        assert 0x0112 not in exif


def test_process_failure_is_reported_not_raised(tmp_path: Path) -> None:
    bad = tmp_path / "broken.png"
    bad.write_bytes(b"not an image")
    (task,) = plan([bad], Pipeline(), tmp_path / "out")
    res = Processor(Pipeline()).process(task)
    assert res.status is Status.FAILED
    assert "UnidentifiedImageError" in res.message


def test_process_cancelled_before_work(make_img, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    (task,) = plan([make_img("a.png")], Pipeline(), tmp_path / "out")
    tok = CancelToken()
    tok.cancel()
    res = Processor(Pipeline()).process(task, tok)
    assert res.status is Status.CANCELLED
    assert not task.outputs[0].path.exists()


def test_video_needs_ffmpeg(tmp_path: Path) -> None:
    clip = tmp_path / "c.mp4"
    clip.write_bytes(b"x")
    (task,) = plan([clip], Pipeline(), tmp_path / "o")
    proc = Processor(Pipeline(), ffmpeg=None)
    proc.ffmpeg = None
    res = proc.process(task)
    assert res.status is Status.FAILED and "ffmpeg not found" in res.message


def test_video_pipeline(sample_video: Path, tmp_path: Path) -> None:
    p = Pipeline(preset="yt-thumb", video_gif=True, gif_duration=1.0, gif_width=160)
    (task,) = plan([sample_video], p, tmp_path / "o")
    res = Processor(p).process(task)
    assert res.status is Status.OK, res.message
    assert all(o.path.is_file() for o in task.outputs)
    assert len(res.log) == 2


def test_remove_background_requires_extra(monkeypatch: pytest.MonkeyPatch) -> None:
    import mediabatch.background as bg

    monkeypatch.setattr(bg, "available", lambda: False)
    with pytest.raises(RuntimeError, match="rembg"):
        Processor(Pipeline(remove_background=True))
    with pytest.raises(RuntimeError, match="rembg"):
        bg.remove_background(Image.new("RGB", (4, 4)))


def test_remove_background_uses_lazy_session(make_img, tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import sys
    import types

    import mediabatch.background as bg

    calls: list[str] = []
    fake = types.ModuleType("rembg")
    fake.new_session = lambda model: calls.append(model) or object()  # type: ignore[attr-defined]
    fake.remove = lambda im, session: im  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "rembg", fake)
    monkeypatch.setattr(bg, "available", lambda: True)
    monkeypatch.setattr(bg, "_session", None)
    p = Pipeline(remove_background=True, format=Format.PNG)
    tasks = plan([make_img("a.png"), make_img("b.png")], p, tmp_path / "o")
    proc = Processor(p)
    assert all(proc.process(t).status is Status.OK for t in tasks)
    assert calls == ["u2net"]  # one model load for the whole batch


def test_task_dataclass_defaults() -> None:
    t = Task(index=1, src=Path("a.png"), kind=Kind.IMAGE)
    assert t.outputs == [] and t.skip_reason == ""
