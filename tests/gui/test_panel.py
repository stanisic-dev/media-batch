from __future__ import annotations

from pathlib import Path

import pytest

from mediabatch.encode import Format
from mediabatch.imageops import Corner
from mediabatch.presets import Fit
from mediabatch_gui.pipeline_panel import CUSTOM, PipelinePanel
from mediabatch_gui.theme import DARK
from mediabatch_gui.widgets import Segmented, Toggle


@pytest.fixture
def panel(qtbot) -> PipelinePanel:  # type: ignore[no-untyped-def]
    p = PipelinePanel()
    p.set_theme(DARK)
    qtbot.addWidget(p)
    p.show()
    return p


def test_default_pipeline(panel: PipelinePanel) -> None:
    p = panel.pipeline()
    assert p.preset == "ig-square" and p.format is Format.WEBP and p.strip_exif
    assert p.watermark is None and p.rename == "{stem}"


def test_custom_size(panel: PipelinePanel) -> None:
    panel.preset.setCurrentIndex(panel.preset.findData(CUSTOM))
    assert panel.custom_row.isVisible()
    panel.width_spin.setValue(800)
    panel.height_spin.setValue(600)
    panel.fit.set_value("pad")
    p = panel.pipeline()
    assert (p.preset, p.width, p.height, p.fit) == (None, 800, 600, Fit.PAD)


def test_resize_off_means_no_frame(panel: PipelinePanel) -> None:
    panel.resize_card.set_on(False)
    assert panel.pipeline().frame is None
    assert not panel.resize_card.body.isVisible()


def test_rename_preview_and_validation(panel: PipelinePanel) -> None:
    panel.rename_card.set_on(True)
    panel.set_sample(Path("/x/holiday/IMG_1.jpg"))
    panel.pattern.setText("{parent}_{n:02}")
    assert panel.rename_preview.text() == "IMG_1.jpg  →  holiday_01.webp"
    panel.pattern.setText("{nope}")
    assert "unknown token" in panel.rename_preview.text()
    assert panel.pattern.property("invalid") == "true"
    with pytest.raises(ValueError):
        panel.pipeline()


def test_watermark_fields(panel: PipelinePanel, logo: Path) -> None:
    panel.wm_card.set_on(True)
    panel.logo_path.setText(str(logo))
    panel.corner.setCurrentIndex(panel.corner.findData("top-left"))
    panel.wm_size.setValue(30)
    panel.wm_opacity.setValue(50)
    p = panel.pipeline()
    assert p.watermark == str(logo) and p.watermark_corner is Corner.TOP_LEFT
    assert p.watermark_scale == pytest.approx(0.3) and p.watermark_opacity == pytest.approx(0.5)


def test_video_switches(panel: PipelinePanel) -> None:
    panel.gif.setChecked(False)
    assert not panel.gif_len.isEnabled()
    panel.video_card.set_on(False)
    p = panel.pipeline()
    assert not p.video_gif and not p.video_thumbnail


def test_quality_disabled_for_lossless(panel: PipelinePanel) -> None:
    panel.format.set_value("png")
    panel.format.changed.emit("png")
    assert not panel.quality.isEnabled()


def test_segmented_and_toggle(qtbot) -> None:  # type: ignore[no-untyped-def]
    seg = Segmented([("a", "A"), ("b", "B")], "b")
    qtbot.addWidget(seg)
    got: list[str] = []
    seg.changed.connect(got.append)
    seg._buttons["a"].click()
    assert seg.value() == "a" and got == ["a"]
    seg.set_value("zzz")  # ignored
    assert seg.value() == "a"
    t = Toggle(False)
    qtbot.addWidget(t)
    t.set_colors(DARK)
    t.show()
    t.click()
    assert t.isChecked()
    qtbot.waitUntil(lambda: t.knob == pytest.approx(1.0), timeout=2000)
    assert t.sizeHint().width() == 38 and t.hitButton(None)
    t.grab()  # exercises paintEvent
