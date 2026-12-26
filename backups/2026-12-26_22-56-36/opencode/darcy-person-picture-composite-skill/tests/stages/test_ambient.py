import numpy as np
import pytest

from scripts.core import ColorContext, Layer
from scripts.params import AmbientAdjust
from scripts.stages.ambient import apply_ambient


CTX = ColorContext(
    highlight_color=(0.10, 0.90, 0.10),
    shadow_color=(0.90, 0.10, 0.10),
    dominant_color=(0.20, 0.20, 0.80),
)


def _two_tone(size=16):
    rgba = np.zeros((size, size * 2, 4), dtype=np.float32)
    rgba[..., 3] = 1.0
    rgba[:, :size, :3] = 0.15
    rgba[:, size:, :3] = 0.85
    rgba[1, 1, 3] = 0.5
    return Layer(rgba=rgba, x=2, y=3)


def test_default_identity_copy() -> None:
    layer = _two_tone()
    before = layer.rgba.copy()
    out = apply_ambient(layer, AmbientAdjust(), CTX)
    assert out is not layer and out.rgba is not layer.rgba
    assert np.array_equal(layer.rgba, before) and np.array_equal(out.rgba, layer.rgba)


def test_highlights_tint_bright_pixels_more_than_dark() -> None:
    layer = _two_tone()
    out = apply_ambient(layer, AmbientAdjust(strength=0.5, color=(0.9, 0.2, 0.2)), CTX)
    dark0 = layer.rgba[8, 4, :3]
    dark1 = out.rgba[8, 4, :3]
    bright0 = layer.rgba[8, 20, :3]
    bright1 = out.rgba[8, 20, :3]
    gain_dark = (dark1[0] - dark1[2]) - (dark0[0] - dark0[2])
    gain_bright = (bright1[0] - bright1[2]) - (bright0[0] - bright0[2])
    assert gain_bright > gain_dark + 0.05
    assert gain_dark >= 0.0
    assert np.array_equal(out.rgba[..., 3], layer.rgba[..., 3])


def test_shadows_tint_dark_pixels_more_than_bright() -> None:
    layer = _two_tone()
    out = apply_ambient(layer, AmbientAdjust(shadows_strength=0.6, shadows_color=(0.1, 0.2, 0.9)), CTX)
    dark0 = layer.rgba[8, 4, :3]
    dark1 = out.rgba[8, 4, :3]
    bright0 = layer.rgba[8, 20, :3]
    bright1 = out.rgba[8, 20, :3]
    gain_dark = (dark1[2] - dark1[0]) - (dark0[2] - dark0[0])
    gain_bright = (bright1[2] - bright1[0]) - (bright0[2] - bright0[0])
    assert gain_dark > gain_bright + 0.05
    assert gain_bright >= 0.0
    assert dark1[2] > dark0[2]


def test_null_colors_fall_back_to_context_and_are_linear() -> None:
    layer = _two_tone()
    fallback = apply_ambient(layer, AmbientAdjust(strength=0.4, shadows_strength=0.4), CTX)
    explicit = apply_ambient(
        layer,
        AmbientAdjust(
            strength=0.4, color=CTX.highlight_color,
            shadows_strength=0.4, shadows_color=CTX.shadow_color,
        ),
        CTX,
    )
    assert np.allclose(fallback.rgba, explicit.rgba, atol=1e-6)
    assert fallback.rgba.dtype == np.float32
    assert fallback.rgba[..., :3].min() >= 0.0 and fallback.rgba[..., :3].max() <= 1.0
    assert (fallback.x, fallback.y) == (layer.x, layer.y)
    assert not np.allclose(fallback.rgba[8, 20, :3], layer.rgba[8, 20, :3])
    assert not np.allclose(fallback.rgba[8, 4, :3], layer.rgba[8, 4, :3])
