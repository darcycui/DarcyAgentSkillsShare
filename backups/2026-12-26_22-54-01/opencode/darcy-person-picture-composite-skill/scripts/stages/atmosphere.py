"""S8 大气雾感：线性光 veiling glare 与纵向渐变。"""

from __future__ import annotations

import numpy as np

from scripts.core import (
    ColorContext, Layer, clip_rgb_hue_preserved, linear_to_srgb, srgb_to_linear,
)
from scripts.params import AtmosphereAdjust


def apply_atmosphere(
    layer: Layer, atmosphere: AtmosphereAdjust, context: ColorContext
) -> Layer:
    rgba = np.asarray(layer.rgba, dtype=np.float32)
    if atmosphere.strength <= 0.0:
        return Layer(rgba=rgba.copy(), x=layer.x, y=layer.y)

    rgb = rgba[..., :3]
    alpha = rgba[..., 3]
    height, width = alpha.shape
    color = (
        atmosphere.color
        if atmosphere.color is not None
        else context.dominant_color
    )

    y = (np.arange(height, dtype=np.float32) + 0.5) / float(height)
    ygrad = np.clip(
        1.0 + float(atmosphere.gradient) * (2.0 * y - 1.0), 0.0, 1.0
    ).astype(np.float32)
    k = (float(atmosphere.strength) * ygrad * 0.8).astype(np.float32)[:, None, None]

    lin = srgb_to_linear(rgb)
    fog = srgb_to_linear(np.clip(np.asarray(color, dtype=np.float32), 0.0, 1.0))
    lin = lin * (1.0 - k) + fog * k
    rgb_out = clip_rgb_hue_preserved(linear_to_srgb(lin))
    out = np.concatenate([rgb_out, alpha[..., None]], axis=-1).astype(np.float32)
    return Layer(rgba=out, x=layer.x, y=layer.y)
