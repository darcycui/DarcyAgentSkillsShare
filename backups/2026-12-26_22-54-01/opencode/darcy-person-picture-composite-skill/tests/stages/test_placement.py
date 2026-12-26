import numpy as np
import pytest

from scripts.core import Layer, UserError
from scripts.params import Placement
from scripts.stages.placement import place_portrait
from tests.helpers import person_rgba


def _solid_person(width=16, height=16):
    rgba = np.zeros((height, width, 4), dtype=np.float32)
    rgba[..., :3] = (0.5, 0.5, 0.5)
    rgba[..., 3] = 1.0
    return rgba


def test_default_placement_geometry_matches_manual_calculation() -> None:
    portrait = person_rgba()  # 40x72, 前景 32x64，bbox=(4,4,36,68)
    layer = place_portrait(portrait, (120, 120), Placement())
    assert isinstance(layer, Layer)
    assert layer.rgba.shape == (72, 36, 4) and layer.rgba.dtype == np.float32
    assert (layer.x, layer.y) == (42, 38)
    alpha = layer.rgba[..., 3]
    assert alpha.min() >= 0.0 and alpha.max() <= 1.0
    ys, xs = np.where(alpha >= 128 / 255)
    # 画布坐标：x 42..78，y 38..110（底边 = round(0.92*120)=110）
    assert 42 <= xs.min() + layer.x <= 43 and 76 <= xs.max() + layer.x <= 77
    assert 38 <= ys.min() + layer.y <= 39 and 108 <= ys.max() + layer.y <= 109


def test_premultiplied_alpha_prevents_garbage_color_bleeding() -> None:
    garbage = np.zeros((40, 20, 4), dtype=np.float32)
    garbage[..., :3] = (0.0, 1.0, 0.0)  # 透明区垃圾绿
    garbage[8:32, 4:16, :3] = (0.8, 0.4, 0.3)
    garbage[8:32, 4:16, 3] = 1.0
    # bbox 内部留一列全透明（垃圾绿）孔洞，使缩放后出现半透明边并真正检验预乘 alpha
    garbage[8:32, 10, 3] = 0.0
    original = garbage.copy()
    layer = place_portrait(garbage, (60, 60), Placement(height_ratio=0.6))
    assert np.array_equal(garbage, original)
    alpha = layer.rgba[..., 3]
    rgb = layer.rgba[..., :3]
    assert layer.rgba.shape == (36, 18, 4)
    assert np.any((alpha > 0.05) & (alpha < 0.95))
    visible = alpha > 0.02
    assert np.all(rgb[visible, 1] < rgb[visible, 0] + 0.02)
    assert np.all(np.isfinite(rgb)) and rgb.min() >= 0.0 and rgb.max() <= 1.0
    assert np.all(rgb[alpha <= 1e-6] == 0.0)


def test_horizontal_flip_swaps_left_and_right() -> None:
    src = _solid_person()
    src[:, :8, :3] = (0.8, 0.2, 0.2)
    src[:, 8:, :3] = (0.2, 0.2, 0.8)
    normal = place_portrait(src, (40, 40), Placement(height_ratio=0.5))
    flipped = place_portrait(src, (40, 40), Placement(height_ratio=0.5, flip_horizontal=True))
    assert normal.rgba.shape == (20, 20, 4) and flipped.rgba.shape == (20, 20, 4)
    rgb = normal.rgba[..., :3]
    assert rgb[:, :8, 0].mean() > rgb[:, :8, 2].mean()
    assert rgb[:, 12:, 2].mean() > rgb[:, 12:, 0].mean()
    frgb = flipped.rgba[..., :3]
    assert frgb[:, :8, 2].mean() > frgb[:, :8, 0].mean()
    assert frgb[:, 12:, 0].mean() > frgb[:, 12:, 2].mean()
    assert np.allclose(normal.rgba, flipped.rgba[:, ::-1])


def test_out_of_bounds_rotation_and_no_foreground() -> None:
    src = _solid_person()
    left = place_portrait(src, (40, 40), Placement(center_x=0.0, bottom_y=0.5, height_ratio=0.5))
    assert left.x == -10 and left.y == 0
    rotated = place_portrait(src, (60, 60), Placement(height_ratio=0.5, rotate_deg=8.0))
    assert rotated.rgba.shape[2] == 4
    assert rotated.rgba[..., 3].max() > 0.8
    assert rotated.rgba[..., 3].min() >= 0.0 and rotated.rgba[..., 3].max() <= 1.0
    assert rotated.rgba[..., :3].min() >= 0.0 and rotated.rgba[..., :3].max() <= 1.0
    with pytest.raises(UserError, match="前景"):
        place_portrait(np.zeros((10, 10, 4), dtype=np.float32), (40, 40), Placement())
