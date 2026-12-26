"""S7 方向性重打光：光源方位角语义，线性光低强度 dodge/burn 并保留形体。"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter

from scripts.core import Layer, clip_rgb_hue_preserved, linear_to_srgb, srgb_to_linear
from scripts.params import RelightAdjust


def apply_relight(layer: Layer, relight: RelightAdjust) -> Layer:
    rgba = np.asarray(layer.rgba, dtype=np.float32)
    if not relight.enabled or relight.strength <= 0.0:
        return Layer(rgba=rgba.copy(), x=layer.x, y=layer.y)

    rgb = rgba[..., :3]
    alpha = rgba[..., 3]
    height, width = alpha.shape
    x_coords = np.linspace(-1.0, 1.0, width, dtype=np.float32)[None, :]
    y_coords = np.linspace(-1.0, 1.0, height, dtype=np.float32)[:, None]
    angle = float(np.deg2rad(relight.angle_deg))
    dx = float(np.sin(angle))
    dy = float(-np.cos(angle))
    g = (x_coords * dx + y_coords * dy).astype(np.float32)

    lum = (
        0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    ).astype(np.float64)
    sigma = max(2.0, 0.08 * max(height, width))
    base = gaussian_filter(lum, sigma=sigma).astype(np.float32)
    opaque = alpha >= 0.5
    if opaque.any():
        mean_base = float(base[opaque].mean())
    else:
        mean_base = float(base.mean())
    form = np.clip(base / max(mean_base, 1e-4), 0.6, 1.4).astype(np.float32)

    ev = np.clip(0.5 * float(relight.strength) * g * form, -0.5, 0.5).astype(np.float32)
    gain = np.exp2(ev.astype(np.float64)).astype(np.float32)
    lin = srgb_to_linear(rgb) * gain[..., None]
    rgb_out = clip_rgb_hue_preserved(linear_to_srgb(lin))
    out = np.concatenate([rgb_out, alpha[..., None]], axis=-1).astype(np.float32)
    return Layer(rgba=out, x=layer.x, y=layer.y)
