"""S11 环境光渗边与轮廓光：采样 B1 局部，线性光 screen 提高边缘亮度。"""

from __future__ import annotations

import numpy as np
from scipy import ndimage

from scripts.core import (
    ColorContext, Layer, clip_rgb_hue_preserved, linear_to_srgb, srgb_to_linear,
)
from scripts.params import LightWrapAdjust, RimLightAdjust


def apply_lighting_edges(
    layer: Layer,
    light_wrap: LightWrapAdjust,
    rim_light: RimLightAdjust,
    background_rgb: np.ndarray,
    context: ColorContext,
) -> Layer:
    rgba = np.asarray(layer.rgba, dtype=np.float32)
    light_active = light_wrap.enabled and light_wrap.strength > 0.0
    rim_active = rim_light.enabled and rim_light.strength > 0.0
    if not light_active and not rim_active:
        return Layer(rgba=rgba.copy(), x=layer.x, y=layer.y)

    rgb = rgba[..., :3]
    alpha = rgba[..., 3]
    height, width = alpha.shape
    lin = srgb_to_linear(rgb)
    inside = alpha >= 0.5
    if inside.any():
        dist_in = ndimage.distance_transform_edt(inside).astype(np.float32)
    else:
        dist_in = np.zeros((height, width), dtype=np.float32)

    if light_active:
        width_px = float(light_wrap.width_px)
        sigma = max(width_px / 2.0, 0.5)
        bg = np.asarray(background_rgb, dtype=np.float32)
        bg_h, bg_w = bg.shape[:2]
        ys = int(layer.y) + np.arange(height)
        xs = int(layer.x) + np.arange(width)
        valid = (
            (ys >= 0)[:, None]
            & (ys < bg_h)[:, None]
            & (xs >= 0)[None, :]
            & (xs < bg_w)[None, :]
        )
        if valid.any():
            vy = ys[(ys >= 0) & (ys < bg_h)]
            vx = xs[(xs >= 0) & (xs < bg_w)]
            vy0, vy1 = int(vy.min()), int(vy.max()) + 1
            vx0, vx1 = int(vx.min()), int(vx.max()) + 1
            radius = int(np.ceil(4.0 * sigma)) + 2
            cy0 = max(0, vy0 - radius)
            cy1 = min(bg_h, vy1 + radius)
            cx0 = max(0, vx0 - radius)
            cx1 = min(bg_w, vx1 + radius)
            blurred = ndimage.gaussian_filter(
                bg[cy0:cy1, cx0:cx1], sigma=(sigma, sigma, 0)
            ).astype(np.float32)
            ys_local = np.clip(ys - cy0, 0, cy1 - cy0 - 1)
            xs_local = np.clip(xs - cx0, 0, cx1 - cx0 - 1)
            sample = blurred[np.ix_(ys_local, xs_local)]
        else:
            sample = np.zeros((height, width, 3), dtype=np.float32)

        ramp = np.clip((width_px - dist_in + 1.0) / width_px, 0.0, 1.0).astype(np.float32)
        band = ramp * alpha * valid.astype(np.float32)
        w_eff = np.clip(float(light_wrap.strength) * band, 0.0, 1.0).astype(np.float32)
        bg_lin = srgb_to_linear(sample)
        screen = 1.0 - (1.0 - lin) * (1.0 - bg_lin)
        w3 = w_eff[..., None]
        lin = lin * (1.0 - w3) + screen * w3

    if rim_active:
        width_px = float(rim_light.width_px)
        color = (
            rim_light.color
            if rim_light.color is not None
            else context.highlight_color
        )
        color_arr = np.clip(np.asarray(color, dtype=np.float32), 0.0, 1.0)
        angle = float(np.deg2rad(rim_light.angle_deg))
        dx = float(np.sin(angle))
        dy = float(-np.cos(angle))
        x_coords = np.linspace(-1.0, 1.0, width, dtype=np.float32)[None, :]
        y_coords = np.linspace(-1.0, 1.0, height, dtype=np.float32)[:, None]
        pos = np.clip(x_coords * dx + y_coords * dy, 0.0, 1.0).astype(np.float32)
        ramp = np.clip((width_px - dist_in + 1.0) / width_px, 0.0, 1.0).astype(np.float32)
        band = ramp * alpha
        w_eff = np.clip(
            float(rim_light.strength) * band * pos, 0.0, 1.0
        ).astype(np.float32)
        c_lin = srgb_to_linear(color_arr)
        screen = 1.0 - (1.0 - lin) * (1.0 - c_lin)
        w3 = w_eff[..., None]
        lin = lin * (1.0 - w3) + screen * w3

    rgb_out = clip_rgb_hue_preserved(linear_to_srgb(lin))
    out = np.concatenate([rgb_out, alpha[..., None]], axis=-1).astype(np.float32)
    return Layer(rgba=out, x=layer.x, y=layer.y)
