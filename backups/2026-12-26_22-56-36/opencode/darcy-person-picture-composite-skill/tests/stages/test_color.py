import math

import numpy as np
import pytest

from scripts.core import Layer, rgb_to_lab, skin_mask
from scripts.params import PortraitAdjust
from scripts.stages.color import apply_color


def _two_tone(left, right, size=12):
    rgba = np.zeros((size, size * 2, 4), dtype=np.float32)
    rgba[..., 3] = 1.0
    rgba[:, :size, :3] = left
    rgba[:, size:, :3] = right
    return Layer(rgba=rgba, x=0, y=0)


def _chroma(rgb):
    lab = rgb_to_lab(np.asarray([[rgb]], dtype=np.float32))
    return float(np.hypot(lab[0, 0, 1], lab[0, 0, 2]))


def _dist(a, b):
    return float(np.abs(a - b).sum())


SKIN = (0.80, 0.58, 0.47)
GRAY = (0.5, 0.5, 0.5)
BLUE = (0.2, 0.3, 0.7)


def test_default_and_other_fields_are_ignored() -> None:
    layer = _two_tone(SKIN, GRAY)
    before = layer.rgba.copy()
    out = apply_color(layer, PortraitAdjust())
    assert out is not layer and out.rgba is not layer.rgba
    assert np.array_equal(layer.rgba, before) and np.array_equal(out.rgba, layer.rgba)
    out2 = apply_color(layer, PortraitAdjust(exposure_ev=1.0, contrast=0.5, sharpness=0.4))
    assert np.array_equal(out2.rgba, layer.rgba)


def test_skin_mask_is_zero_on_gray_and_blue() -> None:
    img = np.zeros((8, 24, 3), dtype=np.float32)
    img[:, :8] = SKIN
    img[:, 8:16] = GRAY
    img[:, 16:] = BLUE
    mask = skin_mask(img)
    assert mask[:, :8].mean() > 0.8
    assert float(mask[:, 8:].max()) == 0.0


def test_white_balance_warming_is_attenuated_but_not_blocked_on_skin() -> None:
    layer = _two_tone(SKIN, GRAY)
    orig = layer.rgba[6, 3, :3].copy()
    orig_gray = layer.rgba[6, 20, :3].copy()
    adjust = PortraitAdjust(temperature=60.0)
    free = apply_color(layer, adjust, skin_protect=0.0)
    prot = apply_color(layer, adjust, skin_protect=0.35)
    skin_free = free.rgba[6, 3, :3]
    skin_prot = prot.rgba[6, 3, :3]
    assert skin_free[0] > orig[0] and skin_free[2] < orig[2]
    assert skin_prot[0] > orig[0] and skin_prot[2] < orig[2]
    assert _dist(skin_prot, orig) < _dist(skin_free, orig)
    assert not np.allclose(skin_prot, orig, atol=0.01)
    assert np.allclose(prot.rgba[6, 20, :3], free.rgba[6, 20, :3], atol=1e-5)
    assert _dist(prot.rgba[6, 20, :3], orig_gray) > 0.05


def test_saturation_protection_strength_is_two_tier_and_non_skin_unchanged() -> None:
    layer = _two_tone(SKIN, GRAY)
    orig_skin = layer.rgba[6, 3, :3]
    orig_gray = layer.rgba[6, 20, :3]
    adjust = PortraitAdjust(saturation=1.0)
    free = apply_color(layer, adjust, skin_protect=0.0)
    full = apply_color(layer, adjust, skin_protect=1.0)
    assert _chroma(free.rgba[6, 3, :3]) > _chroma(full.rgba[6, 3, :3]) > _chroma(orig_skin)
    assert _dist(full.rgba[6, 3, :3], orig_skin) < _dist(free.rgba[6, 3, :3], orig_skin)
    assert _dist(full.rgba[6, 3, :3], orig_skin) > 0.02
    assert np.allclose(full.rgba[6, 20, :3], free.rgba[6, 20, :3], atol=1e-5)
    assert _chroma(full.rgba[6, 20, :3]) > _chroma(orig_gray)
    assert np.allclose(layer.rgba[6, 3, :3], orig_skin)


def test_vibrance_prefers_low_chroma_colors() -> None:
    low = (0.45, 0.50, 0.60)
    high = (0.10, 0.25, 0.90)
    layer = _two_tone(low, high)
    out = apply_color(layer, PortraitAdjust(vibrance=0.8), skin_protect=0.0)
    gain_low = _chroma(out.rgba[6, 3, :3]) / _chroma(low)
    gain_high = _chroma(out.rgba[6, 18, :3]) / _chroma(high)
    assert gain_low > gain_high > 1.0
    assert np.allclose(out.rgba[6, 3, 3], 1.0)


def test_hue_shift_rotates_lab_hue_and_preserves_chroma() -> None:
    blue = (0.25, 0.45, 0.75)
    layer = _two_tone(blue, GRAY)
    out = apply_color(layer, PortraitAdjust(hue_shift=30.0), skin_protect=1.0)
    lab0 = rgb_to_lab(np.asarray([[blue]], dtype=np.float32))[0, 0]
    lab1 = rgb_to_lab(out.rgba[6, 3, :3].reshape(1, 1, 3))[0, 0]
    h0 = math.atan2(lab0[2], lab0[1])
    h1 = math.atan2(lab1[2], lab1[1])
    dh = (h1 - h0 + math.pi) % (2 * math.pi) - math.pi
    assert dh == pytest.approx(math.radians(30.0), abs=math.radians(3.0))
    assert float(np.hypot(lab1[1], lab1[2])) == pytest.approx(float(np.hypot(lab0[1], lab0[2])), rel=0.05)
