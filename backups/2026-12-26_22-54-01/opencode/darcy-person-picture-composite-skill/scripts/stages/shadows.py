"""S12 阴影与倒影：接触阴影（footprint）、投射阴影（乘法衰减场）与压缩模糊倒影图层。"""

from __future__ import annotations

import math

import numpy as np
from scipy import ndimage

from scripts.core import ColorContext, Layer, ShadowField, ShadowLayers
from scripts.params import CastShadowAdjust, ContactShadowAdjust, ReflectionAdjust


def _contact_attenuation(
    solid: np.ndarray, pad: int, h_r: int, w_r: int, contact: ContactShadowAdjust
) -> np.ndarray:
    if not solid.any():
        return np.zeros((h_r, w_r), dtype=np.float32)
    height, width = solid.shape
    offset = int(round(float(contact.offset_y_px)))
    rows_list: list[int] = []
    cols_list: list[int] = []
    for j in range(width):
        rows = np.flatnonzero(solid[:, j])
        if rows.size:
            r_bottom = int(rows[-1])
            rr = pad + r_bottom + offset
            cc = pad + j
            if 0 <= rr < h_r and 0 <= cc < w_r:
                rows_list.append(rr)
                cols_list.append(cc)
    if not rows_list:
        return np.zeros((h_r, w_r), dtype=np.float32)

    sigma = max(float(contact.blur_px) / 2.0, 0.5)
    radius = int(np.ceil(4.0 * sigma)) + 2
    rr_arr = np.asarray(rows_list, dtype=np.int64)
    cc_arr = np.asarray(cols_list, dtype=np.int64)
    cy0 = max(0, int(rr_arr.min()) - radius)
    cy1 = min(h_r, int(rr_arr.max()) + radius + 1)
    cx0 = max(0, int(cc_arr.min()) - radius)
    cx1 = min(w_r, int(cc_arr.max()) + radius + 1)
    crop = np.zeros((cy1 - cy0, cx1 - cx0), dtype=np.float32)
    crop[rr_arr - cy0, cc_arr - cx0] = 1.0
    g_crop = ndimage.gaussian_filter(crop, sigma=sigma).astype(np.float32)
    g_max = float(g_crop.max()) if g_crop.size else 0.0
    if g_max > 0.0:
        out = np.zeros((h_r, w_r), dtype=np.float32)
        out[cy0:cy1, cx0:cx1] = (
            g_crop / g_max * float(contact.opacity)
        ).astype(np.float32)
        return out
    return np.zeros((h_r, w_r), dtype=np.float32)


def _cast_attenuation(
    solid: np.ndarray,
    pad: int,
    h_r: int,
    w_r: int,
    cast: CastShadowAdjust,
    layer_h: int,
) -> np.ndarray:
    length = float(cast.length_ratio) * float(layer_h)
    angle = float(np.deg2rad(cast.angle_deg))
    # 光源方位角（来向）→ 影向取反
    sx = -float(np.sin(angle))
    sy = float(np.cos(angle))

    rows, cols = np.nonzero(solid)
    if rows.size == 0:
        return np.zeros((h_r, w_r), dtype=np.float32)

    bottom_local = int(rows.max())
    denom = max(1.0, float(layer_h) - 1.0)
    hgt = ((bottom_local - rows).astype(np.float64) / denom).astype(np.float32)
    travel = hgt * np.float32(length)
    weight = (1.0 - 0.7 * hgt).astype(np.float32)
    # 所有像素从脚底地面线 (bottom_local, col) 出发，沿影向投射 travel 距离
    rr = pad + bottom_local + sy * travel
    cc = pad + cols.astype(np.float32) + sx * travel
    rr_i = np.clip(np.rint(rr).astype(np.int64), 0, h_r - 1)
    cc_i = np.clip(np.rint(cc).astype(np.int64), 0, w_r - 1)
    bottom_cols = np.flatnonzero(solid[bottom_local, :])
    if bottom_cols.size:
        mean_col_bottom = float(bottom_cols.mean())
    else:
        mean_col_bottom = float(cols.mean())

    s0 = max(float(cast.blur_px) / 2.0, 0.5)
    max_sigma = 2.0 * s0
    radius = int(np.ceil(4.0 * max_sigma)) + 2
    cy0 = max(0, int(rr_i.min()) - radius)
    cy1 = min(h_r, int(rr_i.max()) + radius + 1)
    cx0 = max(0, int(cc_i.min()) - radius)
    cx1 = min(w_r, int(cc_i.max()) + radius + 1)
    cast_src = np.zeros((cy1 - cy0, cx1 - cx0), dtype=np.float32)
    np.add.at(cast_src, (rr_i - cy0, cc_i - cx0), weight)

    rr_axis = (
        np.arange(cy0, cy1, dtype=np.float32) - np.float32(pad + bottom_local)
    )[:, None] * np.float32(sy)
    cc_axis = (
        np.arange(cx0, cx1, dtype=np.float32) - np.float32(pad + mean_col_bottom)
    )[None, :] * np.float32(sx)
    t = np.clip((rr_axis + cc_axis) / np.float32(max(length, 1e-6)), 0.0, 1.0)
    b0 = ndimage.gaussian_filter(cast_src, sigma=0.5 * s0)
    b1 = ndimage.gaussian_filter(cast_src, sigma=1.0 * s0)
    b2 = ndimage.gaussian_filter(cast_src, sigma=2.0 * s0)
    one_minus_t = 1.0 - t
    blurred = one_minus_t**2 * b0 + 2.0 * t * one_minus_t * b1 + t**2 * b2
    fade = 1.0 - 0.75 * t
    raw = blurred * fade
    raw_max = float(raw.max()) if raw.size else 0.0
    if raw_max > 0.0:
        out = np.zeros((h_r, w_r), dtype=np.float32)
        out[cy0:cy1, cx0:cx1] = (raw / raw_max * float(cast.opacity)).astype(
            np.float32
        )
        return out
    return np.zeros((h_r, w_r), dtype=np.float32)


def _resample_rows(rgba: np.ndarray, out_h: int) -> np.ndarray:
    height = rgba.shape[0]
    y = np.arange(out_h, dtype=np.float64)
    src_y = (y + 0.5) * float(height) / float(out_h) - 0.5
    src_y = np.clip(src_y, 0.0, float(height - 1))
    y0 = np.floor(src_y).astype(np.int64)
    y1 = np.minimum(y0 + 1, height - 1)
    frac = (src_y - y0).astype(np.float32)[:, None, None]
    top = rgba[y0].astype(np.float32)
    bottom = rgba[y1].astype(np.float32)
    return (top * (1.0 - frac) + bottom * frac).astype(np.float32)


def _build_reflection(
    layer: Layer,
    rgba: np.ndarray,
    background_size: tuple[int, int],
    reflection: ReflectionAdjust,
) -> Layer | None:
    height, width = rgba.shape[:2]
    flipped = rgba[::-1]
    h_squash = max(1, int(round(height * float(reflection.squash))))
    compressed = _resample_rows(flipped, h_squash)
    h_vis = max(1, int(round(height * float(reflection.length_ratio))))
    take = min(h_squash, h_vis)
    comp = compressed[:take].astype(np.float32)

    rgb = comp[..., :3]
    alpha = comp[..., 3]
    premul = rgb * alpha[..., None]
    pm = np.concatenate([premul, alpha[..., None]], axis=-1).astype(np.float32)

    blur_px = float(reflection.blur_px)
    sn = max(0.3, 0.25 * blur_px)
    sm = max(0.5, 0.6 * blur_px)
    sf = max(0.8, 1.2 * blur_px)
    if take == 1:
        t_row = np.zeros(1, dtype=np.float32)
    else:
        t_row = np.linspace(0.0, 1.0, take, dtype=np.float32)

    fn = ndimage.gaussian_filter(pm, sigma=(sn, sn, 0)).astype(np.float32)
    fm = ndimage.gaussian_filter(pm, sigma=(sm, sm, 0)).astype(np.float32)
    ff = ndimage.gaussian_filter(pm, sigma=(sf, sf, 0)).astype(np.float32)
    w0 = ((1.0 - t_row) ** 2)[:, None, None]
    w1 = (2.0 * t_row * (1.0 - t_row))[:, None, None]
    w2 = (t_row**2)[:, None, None]
    blurred = (w0 * fn + w1 * fm + w2 * ff).astype(np.float32)

    alpha_blur = np.clip(blurred[..., 3], 0.0, 1.0).astype(np.float32)
    denom = np.maximum(alpha_blur, 1e-6)
    rgb_blur = blurred[..., :3] / denom[..., None]
    rgb_blur[alpha_blur <= 1e-6] = 0.0
    rgb_blur = np.clip(rgb_blur, 0.0, 1.0).astype(np.float32)

    fade_row = 1.0 - float(reflection.fade) * t_row
    alpha_final = np.clip(
        alpha_blur * float(reflection.opacity) * fade_row[:, None], 0.0, 1.0
    ).astype(np.float32)

    if reflection.surface_rect is not None:
        bg_w, bg_h = int(background_size[0]), int(background_size[1])
        nx0, ny0, nx1, ny1 = (float(v) for v in reflection.surface_rect)
        rx0 = int(round(nx0 * bg_w))
        ry0 = int(round(ny0 * bg_h))
        rx1 = int(round(nx1 * bg_w))
        ry1 = int(round(ny1 * bg_h))
        x_pos = int(layer.x) + np.arange(width)
        y_pos = int(layer.y) + height + np.arange(take)
        keep = (
            (x_pos[None, :] >= rx0)
            & (x_pos[None, :] < rx1)
            & (y_pos[:, None] >= ry0)
            & (y_pos[:, None] < ry1)
        )
        alpha_final = np.where(keep, alpha_final, 0.0).astype(np.float32)
        rgb_blur = np.where(keep[..., None], rgb_blur, 0.0).astype(np.float32)

    if float(alpha_final.max()) <= 1e-6:
        return None
    out = np.concatenate([rgb_blur, alpha_final[..., None]], axis=-1).astype(np.float32)
    return Layer(rgba=out, x=int(layer.x), y=int(layer.y) + height)


def build_shadow_layers(
    layer: Layer,
    background_size: tuple[int, int],
    contact: ContactShadowAdjust,
    cast: CastShadowAdjust,
    reflection: ReflectionAdjust,
    context: ColorContext,
) -> ShadowLayers:
    del context  # 保留签名；当前阴影颜色由合成端乘法衰减决定，不使用 context
    rgba = np.asarray(layer.rgba, dtype=np.float32)
    height, width = rgba.shape[:2]
    alpha = rgba[..., 3]
    solid = alpha >= 0.5

    length = float(cast.length_ratio) * float(height)
    contact_term = (
        float(contact.blur_px) * 3.0 + abs(float(contact.offset_y_px)) + 2.0
        if contact.enabled
        else 0.0
    )
    cast_term = (
        length + float(cast.blur_px) * 3.0 + 2.0 if cast.enabled else 0.0
    )
    pad = int(math.ceil(max(contact_term, cast_term, 2.0))) + 2
    w_r = width + 2 * pad
    h_r = height + 2 * pad

    attenuation: ShadowField | None = None
    if contact.enabled or cast.enabled:
        zeros = np.zeros((h_r, w_r), dtype=np.float32)
        att_contact = (
            _contact_attenuation(solid, pad, h_r, w_r, contact)
            if contact.enabled
            else zeros
        )
        att_cast = (
            _cast_attenuation(solid, pad, h_r, w_r, cast, height)
            if cast.enabled
            else zeros
        )
        att = np.clip(
            1.0 - (1.0 - att_contact) * (1.0 - att_cast), 0.0, 1.0
        ).astype(np.float32)
        attenuation = ShadowField(
            atten=att, x=int(layer.x) - pad, y=int(layer.y) - pad
        )

    reflection_layer = (
        _build_reflection(layer, rgba, background_size, reflection)
        if reflection.enabled
        else None
    )
    return ShadowLayers(attenuation=attenuation, reflection=reflection_layer)
