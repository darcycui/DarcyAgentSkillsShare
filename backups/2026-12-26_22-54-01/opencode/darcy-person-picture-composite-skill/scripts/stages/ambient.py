"""S6 环境色融入：按亮度权重在线性光中向环境高光/阴影色混合。"""

from __future__ import annotations

import numpy as np

from scripts.core import (
    ColorContext, Layer, clip_rgb_hue_preserved, linear_to_srgb, srgb_to_linear,
)
from scripts.params import AmbientAdjust


def apply_ambient(
    layer: Layer, ambient: AmbientAdjust, context: ColorContext
) -> Layer:
    rgba = np.asarray(layer.rgba, dtype=np.float32)
    if ambient.strength <= 0.0 and ambient.shadows_strength <= 0.0:
        return Layer(rgba=rgba.copy(), x=layer.x, y=layer.y)

    rgb = rgba[..., :3]
    alpha = rgba[..., 3]
    hl = ambient.color if ambient.color is not None else context.highlight_color
    sh = (
        ambient.shadows_color
        if ambient.shadows_color is not None
        else context.shadow_color
    )

    lum = np.clip(
        0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2],
        0.0,
        1.0,
    ).astype(np.float32)
    w_high = lum ** 1.5
    w_shadow = (1.0 - lum) ** 1.5

    lin = srgb_to_linear(rgb)
    if ambient.strength > 0.0:
        a_high = np.clip(float(ambient.strength) * w_high, 0.0, 1.0)[..., None]
        hl_lin = srgb_to_linear(np.asarray(hl, dtype=np.float32))
        lin = lin * (1.0 - a_high) + hl_lin * a_high
    if ambient.shadows_strength > 0.0:
        a_shadow = np.clip(
            float(ambient.shadows_strength) * w_shadow, 0.0, 1.0
        )[..., None]
        sh_lin = srgb_to_linear(np.asarray(sh, dtype=np.float32))
        lin = lin * (1.0 - a_shadow) + sh_lin * a_shadow

    rgb_out = clip_rgb_hue_preserved(linear_to_srgb(lin))
    out = np.concatenate([rgb_out, alpha[..., None]], axis=-1).astype(np.float32)
    return Layer(rgba=out, x=layer.x, y=layer.y)
