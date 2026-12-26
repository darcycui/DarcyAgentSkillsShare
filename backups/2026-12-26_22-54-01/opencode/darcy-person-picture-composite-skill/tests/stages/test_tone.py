import numpy as np
import pytest

from scripts.core import Layer, linear_to_srgb, srgb_to_linear
from scripts.params import PortraitAdjust
from scripts.stages.tone import apply_tone


def _layer(left, right=None, size=16):
    left = np.asarray(left, dtype=np.float32)
    rgba = np.zeros((size, size * 2, 4), dtype=np.float32)
    rgba[..., 3] = 1.0
    rgba[:, :size, :3] = left
    if right is None:
        rgba[:, size:, :3] = left
    else:
        rgba[:, size:, :3] = np.asarray(right, dtype=np.float32)
    return Layer(rgba=rgba, x=0, y=0)


def test_default_is_identity_copy_without_mutation() -> None:
    layer = _layer(0.4, 0.7)
    before = layer.rgba.copy()
    out = apply_tone(layer, PortraitAdjust())
    assert out is not layer and out.rgba is not layer.rgba
    assert np.array_equal(layer.rgba, before)
    assert np.array_equal(out.rgba, layer.rgba)
    assert out.rgba.dtype == np.float32 and (out.x, out.y) == (0, 0)


def test_exposure_linear_expected_and_alpha_unchanged() -> None:
    layer = _layer(0.5, size=8)
    layer.rgba[0, 0, 3] = 0.25
    out = apply_tone(layer, PortraitAdjust(exposure_ev=1.0))
    expected = float(linear_to_srgb(np.array([srgb_to_linear(np.float32(0.5)) * 2.0], dtype=np.float32))[0])
    interior = out.rgba[4, 4, :3]
    assert np.allclose(interior, expected, atol=2e-4)
    dark = apply_tone(layer, PortraitAdjust(exposure_ev=-1.0))
    assert dark.rgba[4, 4, 0] < 0.5
    assert out.rgba[0, 0, 3] == pytest.approx(0.25)
    assert out.rgba[0, 0, 3] == layer.rgba[0, 0, 3]


def test_contrast_pushes_midtones_apart_or_together() -> None:
    layer = _layer(0.3, 0.7)
    more = apply_tone(layer, PortraitAdjust(contrast=0.3))
    less = apply_tone(layer, PortraitAdjust(contrast=-0.3))
    assert more.rgba[8, 2, 0] < 0.3 and more.rgba[8, 20, 0] > 0.7
    assert less.rgba[8, 2, 0] > 0.3 and less.rgba[8, 20, 0] < 0.7
    assert more.rgba[8, 2, 1] == pytest.approx(more.rgba[8, 2, 0], abs=1e-6)


def test_shadows_highlights_whites_blacks_affect_correct_regions() -> None:
    layer = _layer(0.2, 0.8)
    dark = (8, 2)
    bright = (8, 20)

    def vals(adjust, key):
        out = apply_tone(layer, adjust)
        return out.rgba[dark][:3].mean(), out.rgba[bright][:3].mean()

    d, b = vals(PortraitAdjust(shadows=0.6), "shadows")
    assert 0.0 < b - 0.8 < d - 0.2
    d, b = vals(PortraitAdjust(highlights=0.6), "highlights")
    assert 0.0 < d - 0.2 < b - 0.8
    d, b = vals(PortraitAdjust(whites=0.6), "whites")
    assert 0.0 < d - 0.2 < b - 0.8
    d, b = vals(PortraitAdjust(blacks=0.6), "blacks")
    assert 0.0 < b - 0.8 < d - 0.2
    d2, b2 = vals(PortraitAdjust(blacks=-0.6), "blacks_neg")
    assert 0.0 < 0.8 - b2 < 0.2 - d2


def test_gamma_brightens_or_darkens_midtones() -> None:
    layer = _layer(0.5, size=8)
    bright = apply_tone(layer, PortraitAdjust(gamma=1.5))
    dark = apply_tone(layer, PortraitAdjust(gamma=0.7))
    assert bright.rgba[4, 4, 0] == pytest.approx(0.5 ** (1 / 1.5), abs=3e-4)
    assert dark.rgba[4, 4, 0] == pytest.approx(0.5 ** (1 / 0.7), abs=3e-4)
    assert dark.rgba[4, 4, 0] < 0.5 < bright.rgba[4, 4, 0]
