import json

import numpy as np
import pytest

from scripts.core import Layer, UserError
from scripts.quality import (
    DEFAULT_THRESHOLDS, compare_metrics, compare_ratio, compute_stats, evaluate_match,
)
from tests.helpers import solid_rgb, solid_rgba


def _ring_layer(ring_rgb, interior=(0.5, 0.5, 0.5), size: int = 16, ring: int = 3) -> Layer:
    rgba = solid_rgba(size, size, interior, 1.0)
    rgba[:ring, :, :3] = ring_rgb
    rgba[-ring:, :, :3] = ring_rgb
    rgba[:, :ring, :3] = ring_rgb
    rgba[:, -ring:, :3] = ring_rgb
    return Layer(rgba=rgba, x=7, y=7)


def _composite_with_layer(bg: np.ndarray, layer: Layer) -> np.ndarray:
    out = bg.copy()
    h, w = layer.rgba.shape[:2]
    out[layer.y:layer.y + h, layer.x:layer.x + w] = layer.rgba[..., :3]
    return out


def test_compute_stats_uniform_gray_is_json_serializable_and_empty_mask_safe() -> None:
    img = solid_rgb(8, 8, (0.5, 0.5, 0.5))
    stats = compute_stats(img)
    assert stats["luminance_l"] == pytest.approx(53.39, abs=0.6)
    assert stats["contrast_l"] == pytest.approx(0.0, abs=1e-4)
    # skimage rgb2lab 对中性灰存在约 0.003 的色度数值残差，容差取 0.01 保持“近中性”语义
    assert stats["saturation_chroma"] == pytest.approx(0.0, abs=0.01)
    assert stats["warmth_b"] == pytest.approx(0.0, abs=0.01)
    assert stats["sharpness"] == pytest.approx(0.0, abs=1e-5)
    assert stats["noise"] == pytest.approx(0.0, abs=1e-4)
    assert stats["mean_rgb"] == pytest.approx([0.5, 0.5, 0.5], abs=1e-6)
    assert stats["skin_ratio"] == 0.0 and stats["skin_lab"] is None and stats["skin_rgb"] is None
    json.dumps(stats)
    empty = compute_stats(img, mask=np.zeros((8, 8), dtype=bool))
    assert empty["luminance_l"] == 0.0 and empty["skin_lab"] is None


def test_compute_stats_texture_sharpness_noise_and_skin_mask_selection() -> None:
    yy, xx = np.indices((16, 16))
    checker = ((xx + yy) % 2).astype(np.float32)[..., None] * 0.85 + 0.05
    flat = solid_rgb(16, 16, (0.5, 0.5, 0.5))
    cs, fs = compute_stats(checker), compute_stats(flat)
    assert cs["sharpness"] > fs["sharpness"] + 0.05
    assert cs["noise"] > fs["noise"] + 0.05
    skin = solid_rgb(10, 10, (0.80, 0.58, 0.47))
    masked = compute_stats(skin, mask=np.ones((10, 10), dtype=bool))
    assert masked["skin_ratio"] > 0.8
    assert masked["skin_lab"] is not None and masked["skin_rgb"] == pytest.approx([0.8, 0.58, 0.47], abs=1e-4)


def test_compare_ratio_and_metrics_zero_denominator_rules() -> None:
    assert compare_ratio(0.0, 0.0) == 1.0
    assert compare_ratio(0.0, 1e-9) == 1.0
    assert compare_ratio(1.0, 1e-9) is None
    assert compare_ratio(2.0, 4.0) == pytest.approx(0.5)
    cm = compare_metrics({"sharpness": 0.0, "noise": 0.0}, {"sharpness": 0.0, "noise": 2.0})
    assert cm["sharpness_ratio"] == 1.0 and cm["noise_ratio"] is None


def test_evaluate_match_identical_layers_and_skin_shift_delta_e() -> None:
    bg = solid_rgb(30, 30, (0.5, 0.5, 0.5))
    before = Layer(solid_rgba(16, 16, (0.80, 0.58, 0.47), 1.0), x=7, y=7)
    comp = _composite_with_layer(bg, before)
    res = evaluate_match(before, before, bg, comp)
    assert set(["before", "after", "halo_index", "fringe_chroma_index", "skin_shift_delta_e", "thresholds", "warnings"]) <= set(res)
    assert res["skin_shift_delta_e"] == pytest.approx(0.0, abs=1e-6)
    layer_stats = compute_stats(before.rgba[..., :3], before.rgba[..., 3] >= 0.5)
    bg_stats = compute_stats(bg)
    assert res["after"]["delta_l"] == pytest.approx(
        layer_stats["luminance_l"] - bg_stats["luminance_l"], abs=1e-6
    )
    assert res["thresholds"] == DEFAULT_THRESHOLDS
    after = Layer(solid_rgba(16, 16, (0.55, 0.42, 0.36), 1.0), x=7, y=7)
    res2 = evaluate_match(before, after, bg, _composite_with_layer(bg, after))
    assert res2["skin_shift_delta_e"] > DEFAULT_THRESHOLDS["skin_shift_delta_e_max"]
    assert any("skin_shift_delta_e" in w for w in res2["warnings"])


def test_evaluate_match_bright_inner_ring_gives_positive_halo_and_warning() -> None:
    bg = solid_rgb(30, 30, (0.5, 0.5, 0.5))
    layer = _ring_layer((1.0, 1.0, 1.0))
    res = evaluate_match(layer, layer, bg, _composite_with_layer(bg, layer))
    assert res["halo_index"] > DEFAULT_THRESHOLDS["halo_index_abs_max"]
    assert any("halo_index" in w for w in res["warnings"])


def test_evaluate_match_dark_inner_ring_gives_negative_halo() -> None:
    bg = solid_rgb(30, 30, (0.5, 0.5, 0.5))
    layer = _ring_layer((0.02, 0.02, 0.02))
    res = evaluate_match(layer, layer, bg, _composite_with_layer(bg, layer))
    assert res["halo_index"] < -DEFAULT_THRESHOLDS["halo_index_abs_max"]


def test_evaluate_match_colored_inner_ring_gives_positive_fringe_and_warning() -> None:
    bg = solid_rgb(30, 30, (0.5, 0.5, 0.5))
    layer = _ring_layer((1.0, 0.35, 0.0))
    res = evaluate_match(layer, layer, bg, _composite_with_layer(bg, layer))
    assert res["fringe_chroma_index"] > DEFAULT_THRESHOLDS["fringe_chroma_abs_max"]
    assert any("fringe_chroma_index" in w for w in res["warnings"])


def test_evaluate_match_background_stats_use_roi_or_local_neighborhood() -> None:
    bg = solid_rgb(20, 20, (0.9, 0.9, 0.9))
    bg[:, 10:] = (0.05, 0.05, 0.05)
    layer = Layer(solid_rgba(4, 4, (0.5, 0.5, 0.5), 1.0), x=14, y=8)
    comp = _composite_with_layer(bg, layer)
    local = evaluate_match(layer, layer, bg, comp)
    roi = evaluate_match(layer, layer, bg, comp, roi=(0.0, 0.0, 0.5, 1.0))
    assert local["after"]["delta_l"] > 0.0
    assert roi["after"]["delta_l"] < -10.0


def test_evaluate_match_rejects_mismatched_geometry_and_no_skin_no_shift() -> None:
    bg = solid_rgb(20, 20, (0.5, 0.5, 0.5))
    a = Layer(solid_rgba(10, 10, (0.8, 0.58, 0.47), 1.0), x=2, y=2)
    b = Layer(solid_rgba(10, 10, (0.8, 0.58, 0.47), 1.0), x=3, y=2)
    with pytest.raises(UserError, match="几何"):
        evaluate_match(a, b, bg, _composite_with_layer(bg, b))
    gray = Layer(solid_rgba(10, 10, (0.5, 0.5, 0.5), 1.0), x=2, y=2)
    res = evaluate_match(gray, gray, bg, _composite_with_layer(bg, gray))
    assert res["skin_shift_delta_e"] == 0.0
