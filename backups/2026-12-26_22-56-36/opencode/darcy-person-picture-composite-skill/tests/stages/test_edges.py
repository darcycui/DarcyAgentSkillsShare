import numpy as np
import pytest
from scipy.ndimage import distance_transform_edt, gaussian_filter

from scripts.core import Layer
from scripts.params import EdgeAdjust
from scripts.stages.edges import apply_edges


def _square(size=30, lo=5, hi=25):
    rgba = np.zeros((size, size, 4), dtype=np.float32)
    rgba[lo:hi, lo:hi, :3] = 0.5
    rgba[lo:hi, lo:hi, 3] = 1.0
    return Layer(rgba=rgba, x=2, y=3)


def test_default_is_identity_copy_and_no_mutation() -> None:
    layer = _square()
    before = layer.rgba.copy()
    out = apply_edges(layer, EdgeAdjust())
    assert out is not layer and out.rgba is not layer.rgba
    assert np.array_equal(out.rgba, layer.rgba) and np.array_equal(layer.rgba, before)
    out2 = apply_edges(layer, EdgeAdjust(choke_px=0, feather_px=0, decontaminate=0, matte_cleanup=0))
    assert np.array_equal(out2.rgba, layer.rgba)


def test_choke_uses_distance_field_from_alpha_half() -> None:
    layer = _square()
    alpha_in = layer.rgba[..., 3]
    out = apply_edges(layer, EdgeAdjust(choke_px=2.0))
    expected = np.clip(distance_transform_edt(alpha_in > 0.5) - 2.0, 0.0, 1.0) * alpha_in
    assert np.allclose(out.rgba[..., 3], expected, atol=1e-6)
    out_alpha = out.rgba[..., 3]
    ys, xs = np.where(out_alpha > 0.5)
    assert (ys.min(), ys.max(), xs.min(), xs.max()) == (7, 22, 7, 22)
    assert out_alpha[5, 5] == 0.0 and out_alpha[15, 15] == 1.0
    assert np.array_equal(out.rgba[..., :3], layer.rgba[..., :3])


def test_feather_widens_transition_with_strength() -> None:
    layer = _square(size=40, lo=10, hi=30)
    original = layer.rgba[..., 3]
    assert not np.any((original > 0.05) & (original < 0.95))
    out4 = apply_edges(layer, EdgeAdjust(feather_px=4.0))
    out10 = apply_edges(layer, EdgeAdjust(feather_px=10.0))
    semi4 = np.sum((out4.rgba[..., 3] > 0.05) & (out4.rgba[..., 3] < 0.95))
    semi10 = np.sum((out10.rgba[..., 3] > 0.05) & (out10.rgba[..., 3] < 0.95))
    assert semi10 > semi4 > 0
    assert out4.rgba[..., 3].min() >= 0.0 and out4.rgba[..., 3].max() <= 1.0
    assert np.allclose(out4.rgba[..., 3], gaussian_filter(original, sigma=2.0), atol=1e-5)


def test_decontaminate_pulls_inner_foreground_color_into_edge_band() -> None:
    rgba = np.zeros((40, 40, 4), dtype=np.float32)
    rgba[8:32, 8:32, :3] = (1.0, 1.0, 1.0)  # 模拟旧白背景污染
    rgba[8:32, 8:32, 3] = 1.0
    rgba[11:29, 11:29, :3] = (0.80, 0.55, 0.40)  # 内侧真实前景色
    layer = Layer(rgba, 0, 0)
    before = layer.rgba.copy()
    out = apply_edges(layer, EdgeAdjust(decontaminate=1.0))
    assert np.array_equal(layer.rgba, before)
    assert np.array_equal(out.rgba[..., 3], layer.rgba[..., 3])
    skin = np.array((0.80, 0.55, 0.40), dtype=np.float32)
    edge_before = layer.rgba[8, 20, :3]
    edge_after = out.rgba[8, 20, :3]
    assert np.abs(edge_after - skin).sum() < np.abs(edge_before - skin).sum() * 0.3
    assert edge_after[1] < 0.65
    assert np.allclose(out.rgba[20, 20, :3], skin, atol=1e-4)
    edge2 = out.rgba[20, 31, :3]
    assert np.abs(edge2 - skin).sum() < np.abs(layer.rgba[20, 31, :3] - skin).sum() * 0.3


def test_matte_cleanup_removes_faint_residue_and_tiny_islands() -> None:
    rgba = np.zeros((40, 40, 4), dtype=np.float32)
    rgba[10:30, 10:30, :3] = 0.5
    rgba[10:30, 10:30, 3] = 1.0
    rgba[2, 2, 3] = 0.02
    rgba[35:37, 33:35, :3] = 0.5
    rgba[35:37, 33:35, 3] = 1.0
    layer = Layer(rgba, 0, 0)
    out = apply_edges(layer, EdgeAdjust(matte_cleanup=0.5))
    alpha = out.rgba[..., 3]
    assert alpha[2, 2] == 0.0
    assert np.all(alpha[35:37, 33:35] == 0.0)
    assert np.all(alpha[10:30, 10:30] == 1.0)
    assert np.all(alpha[9, :] == 0.0) and np.all(alpha[:, 9] == 0.0)
