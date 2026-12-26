import numpy as np
import pytest

from scripts.core import Layer
from scripts.params import RelightAdjust
from scripts.stages.relight import apply_relight


def _gray_layer(h=40, w=48, value=0.5):
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[..., :3] = value
    rgba[..., 3] = 1.0
    return Layer(rgba=rgba, x=0, y=0)


def _disabled(layer, angle=90.0, strength=0.8):
    return apply_relight(layer, RelightAdjust(enabled=False, angle_deg=angle, strength=strength))


def test_disabled_or_zero_strength_is_identity() -> None:
    layer = _gray_layer()
    before = layer.rgba.copy()
    for adjust in (
        RelightAdjust(),
        RelightAdjust(enabled=True, angle_deg=90.0, strength=0.0),
        RelightAdjust(enabled=False, angle_deg=-45.0, strength=1.0),
    ):
        out = apply_relight(layer, adjust)
        assert out is not layer and out.rgba is not layer.rgba
        assert np.array_equal(out.rgba, layer.rgba)
    assert np.array_equal(layer.rgba, before)
    assert out.rgba.dtype == np.float32


def test_light_source_direction_angle_semantics() -> None:
    layer = _gray_layer(40, 48, 0.5)
    right = apply_relight(layer, RelightAdjust(enabled=True, angle_deg=90.0, strength=0.8)).rgba[..., 0]
    left = apply_relight(layer, RelightAdjust(enabled=True, angle_deg=-90.0, strength=0.8)).rgba[..., 0]
    assert right[:, 40:].mean() > right[:, :8].mean() + 0.03
    assert left[:, :8].mean() > left[:, 40:].mean() + 0.03
    top = apply_relight(layer, RelightAdjust(enabled=True, angle_deg=0.0, strength=0.8)).rgba[..., 0]
    bottom = apply_relight(layer, RelightAdjust(enabled=True, angle_deg=180.0, strength=0.8)).rgba[..., 0]
    assert top[:8, :].mean() > top[32:, :].mean() + 0.03
    assert bottom[32:, :].mean() > bottom[:8, :].mean() + 0.03
    # 中间列/行接近不变（g≈0）
    assert right[20, 24] == pytest.approx(0.5, abs=0.01)


def test_form_preserves_shading_and_modulates_exposure() -> None:
    rgba = np.zeros((60, 40, 4), dtype=np.float32)
    rgba[:30, :, :3] = 0.15
    rgba[30:, :, :3] = 0.70
    rgba[..., 3] = 1.0
    layer = Layer(rgba=rgba, x=0, y=0)
    out = apply_relight(layer, RelightAdjust(enabled=True, angle_deg=90.0, strength=0.8))
    top_gain = out.rgba[10, 36, 0] - 0.15
    bottom_gain = out.rgba[50, 36, 0] - 0.70
    assert bottom_gain > top_gain + 0.02
    assert out.rgba[50, 36, 0] > out.rgba[10, 36, 0] + 0.3
    assert np.array_equal(out.rgba[..., 3], layer.rgba[..., 3])
    assert np.array_equal(rgba, layer.rgba)


def test_strength_is_monotonic_and_bounded() -> None:
    layer = _gray_layer(40, 48, 0.5)
    weak = apply_relight(layer, RelightAdjust(enabled=True, angle_deg=90.0, strength=0.2))
    strong = apply_relight(layer, RelightAdjust(enabled=True, angle_deg=90.0, strength=0.8))
    assert strong.rgba[20, 44, 0] > weak.rgba[20, 44, 0] > 0.5
    assert strong.rgba[20, 3, 0] < weak.rgba[20, 3, 0] < 0.5
    for out in (weak, strong):
        rgb = out.rgba[..., :3]
        assert rgb.min() >= 0.0 and rgb.max() <= 1.0
        assert out.rgba.dtype == np.float32
        assert (out.x, out.y) == (layer.x, layer.y)
