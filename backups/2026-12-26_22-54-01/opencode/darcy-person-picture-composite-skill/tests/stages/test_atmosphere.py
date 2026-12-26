import numpy as np
import pytest

from scripts.core import ColorContext, Layer, rgb_to_lab
from scripts.params import AtmosphereAdjust
from scripts.stages.atmosphere import apply_atmosphere


CTX = ColorContext(
    highlight_color=(0.95, 0.85, 0.6),
    shadow_color=(0.15, 0.2, 0.35),
    dominant_color=(0.35, 0.5, 0.75),
)


def _checker(h=24, w=32):
    yy, xx = np.indices((h, w))
    pattern = (((xx // 4) + (yy // 4)) % 2).astype(np.float32)
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[..., :3] = pattern[..., None] * 0.6 + 0.2
    rgba[..., 3] = 1.0
    rgba[2, 2, 3] = 0.4
    return Layer(rgba=rgba, x=1, y=1)


def test_zero_strength_is_identity_copy() -> None:
    layer = _checker()
    before = layer.rgba.copy()
    out = apply_atmosphere(layer, AtmosphereAdjust(), CTX)
    assert out is not layer and out.rgba is not layer.rgba
    assert np.array_equal(out.rgba, layer.rgba) and np.array_equal(layer.rgba, before)
    out2 = apply_atmosphere(layer, AtmosphereAdjust(strength=0.0, color=(1.0, 0.0, 0.0), gradient=1.0), CTX)
    assert np.array_equal(out2.rgba, layer.rgba)


def test_fog_reduces_contrast_and_lifts_dark_areas_in_linear_light() -> None:
    layer = _checker()
    out = apply_atmosphere(layer, AtmosphereAdjust(strength=0.8, color=(0.8, 0.8, 0.8)), CTX)
    L0 = rgb_to_lab(layer.rgba[..., :3])[..., 0]
    L1 = rgb_to_lab(out.rgba[..., :3])[..., 0]
    assert L1.std() < L0.std() * 0.8
    dark = L0 < np.median(L0)
    assert L1[dark].mean() > L0[dark].mean() + 3.0
    assert np.allclose(out.rgba[..., 3], layer.rgba[..., 3])
    assert out.rgba[..., :3].min() >= 0.0 and out.rgba[..., :3].max() <= 1.0
    assert np.array_equal(layer.rgba, _checker().rgba)


def test_gradient_controls_vertical_fog_distribution() -> None:
    rgba = np.zeros((40, 16, 4), dtype=np.float32)
    rgba[..., :3] = 0.2
    rgba[..., 3] = 1.0
    layer = Layer(rgba, 0, 0)
    white = (1.0, 1.0, 1.0)
    down = apply_atmosphere(layer, AtmosphereAdjust(strength=0.6, color=white, gradient=1.0), CTX)
    assert down.rgba[-4:, :, :3].mean() > down.rgba[:4, :, :3].mean() + 0.25
    up = apply_atmosphere(layer, AtmosphereAdjust(strength=0.6, color=white, gradient=-1.0), CTX)
    assert up.rgba[:4, :, :3].mean() > up.rgba[-4:, :, :3].mean() + 0.25
    flat = apply_atmosphere(layer, AtmosphereAdjust(strength=0.6, color=white, gradient=0.0), CTX)
    assert flat.rgba[0, 8, 0] == pytest.approx(flat.rgba[-1, 8, 0], abs=1e-5)
    assert down.rgba[0, 8, 0] < flat.rgba[0, 8, 0]
    assert down.rgba[-1, 8, 0] == pytest.approx(flat.rgba[-1, 8, 0], abs=1e-4)


def test_null_color_uses_context_dominant_color() -> None:
    layer = _checker()
    auto = apply_atmosphere(layer, AtmosphereAdjust(strength=0.4), CTX)
    explicit = apply_atmosphere(
        layer, AtmosphereAdjust(strength=0.4, color=CTX.dominant_color), CTX
    )
    assert np.allclose(auto.rgba, explicit.rgba, atol=1e-6)
    assert not np.allclose(auto.rgba[..., :3], layer.rgba[..., :3], atol=0.01)
    assert auto.rgba.dtype == np.float32
