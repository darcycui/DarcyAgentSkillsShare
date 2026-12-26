"""S5 选择性肤色调整：候选图像全图计算，最后按软肤色蒙版精确混合。"""

from __future__ import annotations

import numpy as np

from scripts.core import (
    Layer, clip_rgb_hue_preserved, lab_to_rgb, linear_to_srgb, rgb_to_lab, skin_mask,
    srgb_to_linear, white_balance_gains,
)
from scripts.params import SkinAdjust


def _is_identity(skin: SkinAdjust) -> bool:
    return (
        skin.temperature == 0.0
        and skin.hue_shift == 0.0
        and skin.saturation == 0.0
        and skin.luminance == 0.0
    )


def apply_skin(layer: Layer, skin: SkinAdjust) -> Layer:
    rgba = np.asarray(layer.rgba, dtype=np.float32)
    if _is_identity(skin):
        return Layer(rgba=rgba.copy(), x=layer.x, y=layer.y)

    origin = rgba[..., :3].astype(np.float32)
    alpha = rgba[..., 3]
    mask = skin_mask(origin)
    if float(mask.max()) <= 0.0:
        return Layer(rgba=rgba.copy(), x=layer.x, y=layer.y)

    cand = origin
    if skin.temperature != 0.0:
        gains = white_balance_gains(skin.temperature, 0.0)
        lin = srgb_to_linear(cand) * np.asarray(gains, dtype=np.float32)
        cand = clip_rgb_hue_preserved(linear_to_srgb(lin))

    if (
        skin.hue_shift != 0.0
        or skin.saturation != 0.0
        or skin.luminance != 0.0
    ):
        lab = rgb_to_lab(cand)
        L2 = lab[..., 0] + 100.0 * float(skin.luminance)
        factor = 1.0 + float(skin.saturation)
        theta = float(np.deg2rad(skin.hue_shift))
        cos_t = float(np.cos(theta))
        sin_t = float(np.sin(theta))
        a = lab[..., 1]
        b = lab[..., 2]
        a2 = factor * (a * cos_t - b * sin_t)
        b2 = factor * (a * sin_t + b * cos_t)
        lab2 = np.stack([L2, a2, b2], axis=-1).astype(np.float32)
        cand = clip_rgb_hue_preserved(lab_to_rgb(lab2))

    out_rgb = origin + (cand - origin) * mask[..., None]
    out_rgb = clip_rgb_hue_preserved(out_rgb)
    out = np.concatenate([out_rgb, alpha[..., None]], axis=-1).astype(np.float32)
    return Layer(rgba=out, x=layer.x, y=layer.y)
