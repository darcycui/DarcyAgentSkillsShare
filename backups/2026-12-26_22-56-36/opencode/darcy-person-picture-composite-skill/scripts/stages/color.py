"""S4 色彩基础与肤色分档保护：白平衡不屏蔽，Lab 色彩调整按肤色衰减。"""

from __future__ import annotations

import numpy as np

from scripts.core import (
    Layer, clip_rgb_hue_preserved, lab_to_rgb, linear_to_srgb, rgb_to_lab, skin_mask,
    srgb_to_linear, white_balance_gains,
)
from scripts.params import PortraitAdjust


def _is_identity(adjust: PortraitAdjust) -> bool:
    return (
        adjust.temperature == 0.0
        and adjust.tint == 0.0
        and adjust.saturation == 0.0
        and adjust.vibrance == 0.0
        and adjust.hue_shift == 0.0
    )


def apply_color(
    layer: Layer,
    adjust: PortraitAdjust,
    skin_protect: float = 0.35,
) -> Layer:
    rgba = np.asarray(layer.rgba, dtype=np.float32)
    if _is_identity(adjust):
        return Layer(rgba=rgba.copy(), x=layer.x, y=layer.y)

    rgb = rgba[..., :3].astype(np.float32).copy()
    alpha = rgba[..., 3]
    mask = skin_mask(rgb)

    if adjust.temperature != 0.0 or adjust.tint != 0.0:
        gains = white_balance_gains(adjust.temperature, adjust.tint)
        lin = srgb_to_linear(rgb) * np.asarray(gains, dtype=np.float32)
        wb = clip_rgb_hue_preserved(linear_to_srgb(lin))
        w1 = 1.0 - 0.3 * float(skin_protect) * mask
        rgb = rgb + (wb - rgb) * w1[..., None]

    if (
        adjust.saturation != 0.0
        or adjust.vibrance != 0.0
        or adjust.hue_shift != 0.0
    ):
        base = clip_rgb_hue_preserved(rgb)
        lab = rgb_to_lab(base)
        L = lab[..., 0]
        a = lab[..., 1]
        b = lab[..., 2]
        chroma = np.hypot(a, b)
        factor = (
            1.0
            + adjust.saturation
            + adjust.vibrance * np.clip(1.0 - chroma / 100.0, 0.0, 1.0)
        )
        theta = float(np.deg2rad(adjust.hue_shift))
        cos_t = float(np.cos(theta))
        sin_t = float(np.sin(theta))
        a2 = factor * (a * cos_t - b * sin_t)
        b2 = factor * (a * sin_t + b * cos_t)
        lab_adj = np.stack([L, a2, b2], axis=-1).astype(np.float32)
        adj = lab_to_rgb(lab_adj)
        w2 = 1.0 - 0.7 * float(skin_protect) * mask
        rgb = rgb + (adj - rgb) * w2[..., None]

    rgb_out = clip_rgb_hue_preserved(rgb)
    out = np.concatenate([rgb_out, alpha[..., None]], axis=-1).astype(np.float32)
    return Layer(rgba=out, x=layer.x, y=layer.y)
