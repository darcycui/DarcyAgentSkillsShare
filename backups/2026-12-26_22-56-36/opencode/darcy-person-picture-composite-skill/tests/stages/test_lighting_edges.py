import numpy as np
import pytest

from scripts.core import ColorContext, Layer
from scripts.params import LightWrapAdjust, RimLightAdjust
from scripts.stages.lighting_edges import apply_lighting_edges


CTX = ColorContext(
    highlight_color=(0.10, 0.90, 0.10),
    shadow_color=(0.30, 0.20, 0.10),
    dominant_color=(0.50, 0.50, 0.50),
)


def _block_layer(x=0, y=0):
    # 带 10px 透明边距的 60x60 图层，中间 40x40 不透明中性灰（alpha 全 1 的输入是错的）
    rgba = np.zeros((60, 60, 4), dtype=np.float32)
    rgba[10:50, 10:50, :3] = 0.5
    rgba[10:50, 10:50, 3] = 1.0
    rgba[0, 0, 3] = 0.3
    return Layer(rgba=rgba, x=x, y=y)


def _dual_bg(h=60, w=80):
    bg = np.empty((h, w, 3), dtype=np.float32)
    bg[:, :w // 2] = (0.85, 0.10, 0.10)
    bg[:, w // 2:] = (0.10, 0.20, 0.90)
    return bg


def test_disabled_is_identity_copy() -> None:
    layer = _block_layer()
    bg = _dual_bg()
    before = layer.rgba.copy()
    out = apply_lighting_edges(layer, LightWrapAdjust(), RimLightAdjust(), bg, CTX)
    assert out is not layer and out.rgba is not layer.rgba
    assert np.array_equal(out.rgba, layer.rgba) and np.array_equal(layer.rgba, before)
    out2 = apply_lighting_edges(
        layer,
        LightWrapAdjust(enabled=False, strength=0.8, width_px=12),
        RimLightAdjust(enabled=False, strength=0.8, width_px=8),
        bg, CTX,
    )
    assert np.array_equal(out2.rgba, layer.rgba)


def test_light_wrap_samples_blurred_per_side_background_colors() -> None:
    layer = _block_layer(x=10, y=0)  # 前景块画布 x=20..60，跨越 B 的 x=40 分界
    bg = _dual_bg()
    bg_before = bg.copy()
    out = apply_lighting_edges(
        layer, LightWrapAdjust(enabled=True, strength=0.8, width_px=12),
        RimLightAdjust(), bg, CTX,
    )
    assert np.array_equal(bg, bg_before)
    assert np.array_equal(out.rgba[..., 3], layer.rgba[..., 3])
    left_edge = out.rgba[30, 10, :3]
    right_edge = out.rgba[30, 49, :3]
    center = out.rgba[30, 30, :3]
    assert left_edge[0] > left_edge[2] + 0.1
    assert right_edge[2] > right_edge[0] + 0.1
    assert np.allclose(center, layer.rgba[30, 30, :3], atol=1e-4)
    assert not np.allclose(out.rgba[15, 15, :3], layer.rgba[15, 15, :3], atol=0.02)
    # 部分出画的图层也不崩溃，越界不能采样到垃圾
    off = _block_layer(x=-5, y=-5)
    out_off = apply_lighting_edges(off, LightWrapAdjust(enabled=True, strength=0.5, width_px=10), RimLightAdjust(), bg, CTX)
    assert np.all(np.isfinite(out_off.rgba)) and np.array_equal(out_off.rgba[..., 3], off.rgba[..., 3])


def test_rim_light_only_brightens_light_facing_side() -> None:
    layer = _block_layer()
    bg = np.full((60, 60, 3), 0.5, dtype=np.float32)
    right = apply_lighting_edges(
        layer, LightWrapAdjust(),
        RimLightAdjust(enabled=True, strength=0.9, angle_deg=90.0, width_px=8, color=(1.0, 1.0, 1.0)),
        bg, CTX,
    )
    assert right.rgba[30, 49, 0] > layer.rgba[30, 49, 0] + 0.15
    assert np.allclose(right.rgba[30, 10, :3], layer.rgba[30, 10, :3], atol=1e-4)
    assert np.allclose(right.rgba[30, 30, :3], layer.rgba[30, 30, :3], atol=1e-4)
    top = apply_lighting_edges(
        layer, LightWrapAdjust(),
        RimLightAdjust(enabled=True, strength=0.9, angle_deg=0.0, width_px=8, color=(1.0, 1.0, 1.0)),
        bg, CTX,
    )
    assert top.rgba[10, 30, 0] > layer.rgba[10, 30, 0] + 0.15
    assert np.allclose(top.rgba[49, 30, :3], layer.rgba[49, 30, :3], atol=1e-4)


def test_rim_null_color_uses_context_highlight_and_alpha_unchanged() -> None:
    layer = _block_layer()
    before = layer.rgba.copy()
    bg = np.full((60, 60, 3), 0.5, dtype=np.float32)
    adjust = RimLightAdjust(enabled=True, strength=0.9, angle_deg=90.0, width_px=8, color=None)
    auto = apply_lighting_edges(layer, LightWrapAdjust(), adjust, bg, CTX)
    explicit = apply_lighting_edges(
        layer, LightWrapAdjust(), RimLightAdjust(enabled=True, strength=0.9, angle_deg=90.0, width_px=8, color=CTX.highlight_color), bg, CTX
    )
    assert np.allclose(auto.rgba, explicit.rgba, atol=1e-6)
    assert auto.rgba[30, 49, 1] > auto.rgba[30, 49, 0] + 0.1
    assert np.array_equal(layer.rgba, before)
    assert np.array_equal(auto.rgba[..., 3], layer.rgba[..., 3])
    assert auto.rgba[..., :3].min() >= 0.0 and auto.rgba[..., :3].max() <= 1.0
