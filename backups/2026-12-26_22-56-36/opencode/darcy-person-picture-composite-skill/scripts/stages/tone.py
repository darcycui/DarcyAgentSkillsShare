"""S3 影调：线性光曝光与 sRGB 编码域的高光/阴影/白场/黑场/对比度/gamma。"""

from __future__ import annotations

import numpy as np

from scripts.core import Layer, clip_rgb_hue_preserved, linear_to_srgb, srgb_to_linear
from scripts.params import PortraitAdjust


def _is_identity(adjust: PortraitAdjust) -> bool:
    return (
        adjust.exposure_ev == 0.0
        and adjust.contrast == 0.0
        and adjust.highlights == 0.0
        and adjust.shadows == 0.0
        and adjust.whites == 0.0
        and adjust.blacks == 0.0
        and adjust.gamma == 1.0
    )


def apply_tone(layer: Layer, adjust: PortraitAdjust) -> Layer:
    rgba = np.asarray(layer.rgba, dtype=np.float32)
    if _is_identity(adjust):
        return Layer(rgba=rgba.copy(), x=layer.x, y=layer.y)

    rgb = rgba[..., :3]
    alpha = rgba[..., 3]

    lin = srgb_to_linear(rgb) * float(2.0 ** adjust.exposure_ev)
    x = linear_to_srgb(lin).astype(np.float32)

    lum = np.clip(
        0.2126 * x[..., 0] + 0.7152 * x[..., 1] + 0.0722 * x[..., 2],
        0.0,
        1.0,
    ).astype(np.float32)

    if adjust.contrast != 0.0:
        x = 0.5 + (x - 0.5) * (1.0 + adjust.contrast)
    if adjust.shadows != 0.0:
        x = x + 0.3 * adjust.shadows * ((1.0 - lum) ** 2)[..., None]
    if adjust.highlights != 0.0:
        x = x + 0.3 * adjust.highlights * (lum ** 2)[..., None]
    if adjust.whites != 0.0:
        x = x + 0.2 * adjust.whites * (lum ** 3)[..., None]
    if adjust.blacks != 0.0:
        x = x + 0.2 * adjust.blacks * ((1.0 - lum) ** 3)[..., None]

    x = np.clip(x, 0.0, 1.0) ** (1.0 / adjust.gamma)
    rgb_out = clip_rgb_hue_preserved(x)
    out = np.concatenate([rgb_out, alpha[..., None]], axis=-1).astype(np.float32)
    return Layer(rgba=out, x=layer.x, y=layer.y)
