import math

import numpy as np
import pytest

from scripts.core import Layer, rgb_to_lab
from scripts.params import SkinAdjust
from scripts.stages.skin import apply_skin


SKIN = (0.80, 0.58, 0.47)
BLUE = (0.20, 0.30, 0.70)


def _skin_layer(size=16):
    rgba = np.zeros((size, size, 4), dtype=np.float32)
    rgba[..., :3] = SKIN
    rgba[..., 3] = 1.0
    rgba[0, 0, 3] = 0.5
    return Layer(rgba=rgba, x=3, y=4)


def _two_tone(size=16):
    rgba = np.zeros((size, size * 2, 4), dtype=np.float32)
    rgba[..., 3] = 1.0
    rgba[:, :size, :3] = SKIN
    rgba[:, size:, :3] = BLUE
    return Layer(rgba=rgba, x=0, y=0)


def _lab(rgb):
    return rgb_to_lab(np.asarray([[rgb]], dtype=np.float32))[0, 0]


def test_default_identity_and_no_mutation() -> None:
    layer = _skin_layer()
    before = layer.rgba.copy()
    out = apply_skin(layer, SkinAdjust())
    assert out is not layer and out.rgba is not layer.rgba
    assert np.array_equal(layer.rgba, before) and np.array_equal(out.rgba, layer.rgba)


def test_temperature_warms_skin_and_preserves_alpha() -> None:
    layer = _skin_layer()
    out = apply_skin(layer, SkinAdjust(temperature=30.0))
    before = layer.rgba[8, 8, :3]
    after = out.rgba[8, 8, :3]
    assert (after[0] - after[2]) > (before[0] - before[2]) + 0.02
    assert np.array_equal(out.rgba[..., 3], layer.rgba[..., 3])
    assert (out.x, out.y) == (layer.x, layer.y)
    assert np.array_equal(layer.rgba, _skin_layer().rgba)


def test_luminance_saturation_and_hue_shift_on_full_skin() -> None:
    layer = _skin_layer().rgba
    base = (layer[..., :3].copy(), layer[..., 3].copy())
    L0 = _lab(SKIN)[0]
    lum = apply_skin(Layer(layer.copy(), 0, 0), SkinAdjust(luminance=0.2))
    L1 = _lab(lum.rgba[8, 8, :3])[0]
    assert L1 - L0 == pytest.approx(20.0, abs=1.5)
    sat = apply_skin(Layer(layer.copy(), 0, 0), SkinAdjust(saturation=0.3))
    lab0, lab1 = _lab(SKIN), _lab(sat.rgba[8, 8, :3])
    assert np.hypot(lab1[1], lab1[2]) > np.hypot(lab0[1], lab0[2]) + 1.0
    hue = apply_skin(Layer(layer.copy(), 0, 0), SkinAdjust(hue_shift=10.0))
    lab2 = _lab(hue.rgba[8, 8, :3])
    dh = (math.atan2(lab2[2], lab2[1]) - math.atan2(lab0[2], lab0[1]) + math.pi) % (2 * math.pi) - math.pi
    assert dh == pytest.approx(math.radians(10.0), abs=math.radians(2.0))
    assert np.array_equal(layer[..., :3], base[0]) and np.array_equal(layer[..., 3], base[1])


def test_non_skin_neighbor_is_exactly_untouched() -> None:
    layer = _two_tone()
    adjust = SkinAdjust(temperature=30.0, hue_shift=10.0, saturation=0.3, luminance=0.2)
    out = apply_skin(layer, adjust)
    assert np.array_equal(out.rgba[:, 16:, :3], layer.rgba[:, 16:, :3])
    assert np.array_equal(out.rgba[:, 16:, 3], layer.rgba[:, 16:, 3])
    assert not np.allclose(out.rgba[8, 6, :3], layer.rgba[8, 6, :3], atol=0.02)
    assert np.array_equal(out.rgba[:, :16, 3], layer.rgba[:, :16, 3])
