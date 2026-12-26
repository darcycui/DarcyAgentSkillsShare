import numpy as np
import pytest
from scipy.ndimage import gaussian_filter

from scripts.core import Layer
from scripts.params import PortraitAdjust
from scripts.quality import compute_stats
from scripts.stages.texture import apply_texture


def _checker(h=60, w=40):
    yy, xx = np.indices((h, w))
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[..., 0] = ((xx + yy) % 2) * 0.8 + 0.1
    rgba[..., 1] = rgba[..., 0]
    rgba[..., 2] = rgba[..., 0]
    rgba[..., 3] = 1.0
    rgba[0, 0, 3] = 0.5
    return Layer(rgba=rgba, x=1, y=2)


def _split(a=0.3, b=0.7, h=40, w=40):
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[:, :w // 2, :3] = a
    rgba[:, w // 2:, :3] = b
    rgba[..., 3] = 1.0
    return Layer(rgba, 0, 0)


def _mad(noise):
    return float(np.mean(np.abs(noise)))


def test_default_and_non_texture_fields_are_identity() -> None:
    layer = _checker()
    before = layer.rgba.copy()
    out = apply_texture(layer, PortraitAdjust(), seed=1)
    assert out is not layer and out.rgba is not layer.rgba
    assert np.array_equal(out.rgba, layer.rgba) and np.array_equal(layer.rgba, before)
    out2 = apply_texture(layer, PortraitAdjust(exposure_ev=1.0, temperature=50.0), seed=3)
    assert np.array_equal(out2.rgba, layer.rgba)


def test_clarity_creates_local_overshoot_and_sharpness_changes_gradient_energy() -> None:
    layer = _split()
    out = apply_texture(layer, PortraitAdjust(clarity=0.8))
    assert out.rgba[..., :3].max() > layer.rgba[..., :3].max() + 0.02
    assert out.rgba[..., :3].min() < layer.rgba[..., :3].min() - 0.02
    assert out.rgba[20, 5, 0] == pytest.approx(0.3, abs=0.02)
    checker = _checker()
    flat_px = compute_stats(checker.rgba[..., :3])["sharpness"]
    more = apply_texture(checker, PortraitAdjust(sharpness=0.8))
    less = apply_texture(checker, PortraitAdjust(sharpness=-0.8))
    assert compute_stats(more.rgba[..., :3])["sharpness"] > flat_px * 1.1
    assert compute_stats(less.rgba[..., :3])["sharpness"] < flat_px * 0.9
    assert np.array_equal(out.rgba[..., 3], layer.rgba[..., 3])


def test_dof_keeps_focus_region_and_blurs_far_rows() -> None:
    layer = _checker(60, 40)
    out = apply_texture(
        layer,
        PortraitAdjust(dof_blur_px=20.0, dof_focus_y=0.25, dof_range=0.5),
    )
    x_in = layer.rgba[..., 0]
    x_out = out.rgba[..., 0]
    # 焦点 0.25、范围 0.5 → 行 0..30 在内；第 0..19 行完全在焦内
    assert np.allclose(x_out[:20], x_in[:20], atol=1e-6)
    assert np.allclose(out.rgba[:20, :, :3], layer.rgba[:20, :, :3], atol=1e-6)
    def hf(arr):
        return float(np.mean(np.diff(arr, axis=1) ** 2))
    assert hf(x_out[50:60]) < hf(x_in[50:60]) * 0.05
    assert hf(x_out[:10]) == pytest.approx(hf(x_in[:10]), rel=1e-5)
    assert np.array_equal(out.rgba[..., 3], layer.rgba[..., 3])


def test_grain_is_luminance_dependent_seeded_and_size_correlated() -> None:
    rgba = np.zeros((64, 64, 4), dtype=np.float32)
    rgba[:, :32, :3] = 0.15
    rgba[:, 32:, :3] = 0.85
    rgba[..., 3] = 1.0
    rgba[0, 0, 3] = 0.6
    layer = Layer(rgba, 0, 0)
    adjust = PortraitAdjust(grain_strength=0.5, grain_size_px=1.0)
    out1 = apply_texture(layer, adjust, seed=42)
    out2 = apply_texture(layer, adjust, seed=42)
    out3 = apply_texture(layer, adjust, seed=43)
    assert np.array_equal(out1.rgba, out2.rgba)
    assert not np.array_equal(out1.rgba, out3.rgba)
    noise = out1.rgba[..., 0] - layer.rgba[..., 0]
    dark_mad = _mad(noise[6:58, 6:26])
    bright_mad = _mad(noise[6:58, 38:58])
    assert dark_mad > bright_mad * 1.5
    assert dark_mad > 0.005
    assert np.array_equal(out1.rgba[..., 3], layer.rgba[..., 3])
    assert np.array_equal(layer.rgba, rgba)

    uniform = Layer(np.full((64, 64, 4), 0.5, dtype=np.float32), 0, 0)
    fine = apply_texture(uniform, PortraitAdjust(grain_strength=0.5, grain_size_px=1.0), seed=7)
    coarse = apply_texture(uniform, PortraitAdjust(grain_strength=0.5, grain_size_px=4.0), seed=7)
    n_fine = fine.rgba[..., 0] - 0.5
    n_coarse = coarse.rgba[..., 0] - 0.5
    def corr(n):
        return float(np.corrcoef(n[:, :-1].ravel(), n[:, 1:].ravel())[0, 1])
    assert corr(n_coarse) > corr(n_fine) + 0.2
    assert np.all(np.isfinite(fine.rgba)) and np.all(np.isfinite(coarse.rgba))
