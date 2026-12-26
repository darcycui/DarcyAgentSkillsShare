"""S10 质感：clarity/锐化（Lab L*）、景深模糊与亮度相关颗粒。"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter

from scripts.core import Layer, clip_rgb_hue_preserved, lab_to_rgb, rgb_to_lab
from scripts.params import PortraitAdjust


def _is_identity(adjust: PortraitAdjust) -> bool:
    return (
        adjust.clarity == 0.0
        and adjust.sharpness == 0.0
        and adjust.dof_blur_px == 0.0
        and adjust.grain_strength == 0.0
    )


def apply_texture(layer: Layer, adjust: PortraitAdjust, seed: int = 0) -> Layer:
    rgba = np.asarray(layer.rgba, dtype=np.float32)
    if _is_identity(adjust):
        return Layer(rgba=rgba.copy(), x=layer.x, y=layer.y)

    rgb = rgba[..., :3].astype(np.float32).copy()
    alpha = rgba[..., 3]
    height, width = rgb.shape[:2]

    if adjust.clarity != 0.0 or adjust.sharpness != 0.0:
        lab = rgb_to_lab(clip_rgb_hue_preserved(rgb)).astype(np.float32).copy()
        L = lab[..., 0].astype(np.float64)
        if adjust.clarity != 0.0:
            sigma = max(2.0, 0.02 * max(height, width))
            L = L + float(adjust.clarity) * (L - gaussian_filter(L, sigma=sigma)) * 2.0
        if adjust.sharpness != 0.0:
            L = L + float(adjust.sharpness) * (L - gaussian_filter(L, sigma=1.0)) * 2.0
        lab[..., 0] = np.clip(L, 0.0, 100.0).astype(np.float32)
        rgb = clip_rgb_hue_preserved(lab_to_rgb(lab))

    if adjust.dof_blur_px > 0.0:
        sigma = float(adjust.dof_blur_px) / 2.0
        blurred = gaussian_filter(rgb, sigma=(sigma, sigma, 0)).astype(np.float32)
        y = (np.arange(height, dtype=np.float64) + 0.5) / float(height)
        half = float(adjust.dof_range) / 2.0
        excess = np.maximum(0.0, np.abs(y - float(adjust.dof_focus_y)) - half)
        denom = max(1e-6, 0.5 - half)
        t = np.clip(excess / denom, 0.0, 1.0)
        w = (t * t * (3.0 - 2.0 * t)).astype(np.float32)[:, None, None]
        rgb = (rgb * (1.0 - w) + blurred * w).astype(np.float32)

    if adjust.grain_strength > 0.0:
        rng = np.random.default_rng(seed)
        sigma_g = max(0.0, (float(adjust.grain_size_px) - 1.0) * 0.75)
        raw_mono = rng.standard_normal((height, width))
        raw_chroma = rng.standard_normal((height, width, 3))
        if sigma_g > 0.0:
            mono = gaussian_filter(raw_mono, sigma=(sigma_g, sigma_g))
            chroma = gaussian_filter(raw_chroma, sigma=(sigma_g, sigma_g, 0))
        else:
            mono = raw_mono
            chroma = raw_chroma
        mono = mono / max(float(mono.std()), 1e-6)
        chroma = chroma - chroma.mean(axis=2, keepdims=True)
        chroma = chroma / max(float(chroma.std()), 1e-6)

        lum = np.clip(
            0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2],
            0.0,
            1.0,
        ).astype(np.float64)
        factor = (0.4 + 1.2 * (1.0 - lum)).astype(np.float32)
        amp = 0.06 * float(adjust.grain_strength)
        noise = (
            factor[..., None] * mono[..., None].astype(np.float32)
            + 0.2 * chroma.astype(np.float32)
        )
        rgb = rgb + amp * noise
        rgb = clip_rgb_hue_preserved(rgb)

    out = np.concatenate([rgb.astype(np.float32), alpha[..., None]], axis=-1).astype(np.float32)
    return Layer(rgba=out, x=layer.x, y=layer.y)
