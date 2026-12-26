import numpy as np
import pytest

from scripts.core import ColorContext, Layer, ShadowField, ShadowLayers
from scripts.params import CastShadowAdjust, ContactShadowAdjust, ReflectionAdjust
from scripts.stages.shadows import build_shadow_layers


CTX = ColorContext(
    highlight_color=(0.8, 0.8, 0.8), shadow_color=(0.1, 0.1, 0.2),
    dominant_color=(0.4, 0.4, 0.5),
)


def _block(w=40, h=60, x=20, y=10):
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[..., :3] = 0.5
    rgba[..., 3] = 1.0
    return Layer(rgba=rgba, x=x, y=y)


def _val(field: ShadowField, cx: int, cy: int) -> float:
    r, c = cy - field.y, cx - field.x
    if r < 0 or c < 0 or r >= field.atten.shape[0] or c >= field.atten.shape[1]:
        return 0.0
    return float(field.atten[r, c])


def _centroid(field: ShadowField):
    r, c = np.indices(field.atten.shape)
    w = field.atten.astype(np.float64)
    s = w.sum()
    return float((w * c).sum() / s) + field.x, float((w * r).sum() / s) + field.y


def _window_row_std(field: ShadowField, cx0: int, cx1: int, cy0: int, cy1: int) -> float:
    c0, c1 = max(0, cx0 - field.x), min(field.atten.shape[1], cx1 - field.x)
    r0, r1 = max(0, cy0 - field.y), min(field.atten.shape[0], cy1 - field.y)
    patch = field.atten[r0:r1, c0:c1].astype(np.float64)
    rows = np.arange(r0, r1)[:, None] + field.y
    total = patch.sum()
    if total <= 0:
        return 0.0
    mean = (rows * patch).sum() / total
    var = (((rows - mean) ** 2) * patch).sum() / total
    return float(np.sqrt(max(var, 0.0)))


def test_all_disabled_returns_empty_shadow_layers() -> None:
    layer = _block()
    before = layer.rgba.copy()
    out = build_shadow_layers(layer, (200, 200), ContactShadowAdjust(), CastShadowAdjust(), ReflectionAdjust(), CTX)
    assert isinstance(out, ShadowLayers)
    assert out.attenuation is None and out.reflection is None
    assert np.array_equal(layer.rgba, before)


def test_contact_shadow_uses_real_bottom_footprint_and_fades_away() -> None:
    layer = _block(w=40, h=60, x=20, y=10)
    contact = ContactShadowAdjust(enabled=True, opacity=0.5, blur_px=10.0, offset_y_px=4.0)
    out = build_shadow_layers(layer, (160, 160), contact, CastShadowAdjust(), ReflectionAdjust(), CTX)
    field = out.attenuation
    assert field is not None and out.reflection is None
    assert field.atten.dtype == np.float32
    assert field.atten.min() >= 0.0 and field.atten.max() <= 1.0
    near = _val(field, 40, 73)  # 底边 y=10+59=69，再 offset +4
    far = _val(field, 40, 104)
    side = _val(field, 100, 73)
    assert near > 0.3 and near <= 0.5 + 1e-4
    assert far < near * 0.1
    assert side < near * 0.5
    # 轮廓每列都生成 footprint：底部左右两列脚下也应有明显衰减
    assert _val(field, 21, 73) > 0.15 and _val(field, 58, 73) > 0.15
    assert np.array_equal(layer.rgba, _block().rgba)


def test_cast_shadow_direction_falloff_and_progressive_blur() -> None:
    layer = _block(w=30, h=50, x=80, y=40)
    base = CastShadowAdjust(enabled=True, angle_deg=90.0, length_ratio=1.0, opacity=0.5, blur_px=6.0)
    right_to_left = build_shadow_layers(layer, (220, 220), ContactShadowAdjust(), base, ReflectionAdjust(), CTX).attenuation
    assert right_to_left is not None
    cx, cy = _centroid(right_to_left)
    assert cx < 85.0 and abs(cy - 89.0) < 5.0
    left_to_right = build_shadow_layers(
        layer, (220, 220), ContactShadowAdjust(),
        CastShadowAdjust(enabled=True, angle_deg=-90.0, length_ratio=1.0, opacity=0.5, blur_px=6.0),
        ReflectionAdjust(), CTX,
    ).attenuation
    assert left_to_right is not None
    cx2, _ = _centroid(left_to_right)
    assert cx2 > 105.0
    top_light = build_shadow_layers(
        layer, (220, 220), ContactShadowAdjust(),
        CastShadowAdjust(enabled=True, angle_deg=0.0, length_ratio=1.0, opacity=0.5, blur_px=6.0),
        ReflectionAdjust(), CTX,
    ).attenuation
    assert top_light is not None
    cx3, cy3 = _centroid(top_light)
    assert cy3 > 95.0 and abs(cx3 - 94.5) < 6.0
    near_peak = float(right_to_left.atten[:, (80 - right_to_left.x):(96 - right_to_left.x)].max())
    far_slice = right_to_left.atten[:, (38 - right_to_left.x):(58 - right_to_left.x)]
    assert far_slice.max() < near_peak * 0.8
    near_std = _window_row_std(right_to_left, 86, 96, 70, 115)
    far_std = _window_row_std(right_to_left, 42, 52, 70, 115)
    assert far_std > near_std * 1.05


def test_reflection_flipped_squashed_faded_below_bottom() -> None:
    rgba = np.zeros((60, 40, 4), dtype=np.float32)
    rgba[..., 3] = 1.0
    rgba[:45, :, :3] = (0.8, 0.2, 0.2)
    rgba[45:, :, :3] = (0.2, 0.2, 0.8)
    layer = Layer(rgba, x=20, y=20)
    ref = ReflectionAdjust(enabled=True, opacity=0.5, length_ratio=0.5, blur_px=8.0, fade=0.8, squash=0.8)
    out = build_shadow_layers(layer, (150, 200), ContactShadowAdjust(), CastShadowAdjust(), ref, CTX)
    assert out.attenuation is None and out.reflection is not None
    r = out.reflection
    assert (r.x, r.y) == (20, 80) and r.rgba.shape == (30, 40, 4)
    assert r.rgba[..., 3].min() >= 0.0 and r.rgba[..., 3].max() <= 0.5 + 1e-3
    near_alpha = float(r.rgba[3, 20, 3])
    far_alpha = float(r.rgba[25, 20, 3])
    assert near_alpha > far_alpha * 1.8 > 0.0
    assert r.rgba[3, 20, 2] > r.rgba[3, 20, 0]  # 近端为翻转后的原底部蓝色
    assert r.rgba[27, 20, 0] > r.rgba[27, 20, 2]  # 远端露出翻转后的原上部红色
    assert np.array_equal(layer.rgba, rgba)


def test_reflection_surface_rect_and_opacity_zero_returns_none() -> None:
    layer = _block(w=40, h=60, x=20, y=20)
    ref = ReflectionAdjust(enabled=True, opacity=0.5, length_ratio=0.5, blur_px=6.0, fade=0.85, squash=0.8, surface_rect=(0.0, 0.5, 0.5, 1.0))
    out = build_shadow_layers(layer, (100, 100), ContactShadowAdjust(), CastShadowAdjust(), ref, CTX)
    r = out.reflection
    assert r is not None
    assert float(r.rgba[:, 35, 3].max()) == 0.0
    assert float(r.rgba[25:, :, 3].max()) == 0.0  # 画布 y>=100 超出 surface_rect
    assert r.rgba[5, 5, 3] > 0.0
    empty = build_shadow_layers(
        layer, (100, 100), ContactShadowAdjust(), CastShadowAdjust(),
        ReflectionAdjust(enabled=True, opacity=0.0, surface_rect=None), CTX,
    )
    assert empty.reflection is None
