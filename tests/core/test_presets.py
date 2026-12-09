import pytest

from mediabatch.presets import PRESETS, Fit, get_preset


def test_presets_are_sane() -> None:
    assert len(PRESETS) >= 8
    for key, p in PRESETS.items():
        assert p.key == key and p.width > 0 and p.height > 0 and p.label
    assert get_preset("story").ratio == pytest.approx(9 / 16)
    assert get_preset("web-hd").fit is Fit.CONTAIN


def test_unknown_preset_lists_known() -> None:
    with pytest.raises(ValueError, match="ig-square"):
        get_preset("tiktok-9000")
