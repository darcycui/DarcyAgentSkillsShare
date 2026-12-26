"""S9 蒙版与边缘处理：matte_cleanup → choke → feather → decontaminate。"""

from __future__ import annotations

import numpy as np
from scipy import ndimage

from scripts.core import Layer
from scripts.params import EdgeAdjust


def apply_edges(layer: Layer, edge: EdgeAdjust) -> Layer:
    rgba = np.asarray(layer.rgba, dtype=np.float32)
    if edge == EdgeAdjust():
        return Layer(rgba=rgba.copy(), x=layer.x, y=layer.y)

    rgb = rgba[..., :3].astype(np.float32).copy()
    alpha = rgba[..., 3].astype(np.float32).copy()

    if edge.matte_cleanup > 0.0:
        low = 0.02 + 0.2 * float(edge.matte_cleanup)
        alpha[alpha < low] = 0.0
        labels, count = ndimage.label(alpha > 0.0)
        if count > 0:
            sizes = np.bincount(labels.ravel()).astype(np.float64)
            sizes[0] = 0.0
            max_area = float(sizes.max())
            threshold = max_area * 0.05 * float(edge.matte_cleanup)
            keep = sizes >= threshold
            keep[0] = False
            alpha[~keep[labels]] = 0.0

    if edge.choke_px > 0.0:
        solid = alpha > 0.5
        dist = ndimage.distance_transform_edt(solid).astype(np.float32)
        factor = np.clip(dist - float(edge.choke_px), 0.0, 1.0).astype(np.float32)
        alpha = alpha * factor

    if edge.feather_px > 0.0:
        blurred = ndimage.gaussian_filter(alpha, sigma=float(edge.feather_px) / 2.0)
        alpha = np.clip(blurred, 0.0, 1.0).astype(np.float32)

    if edge.decontaminate > 0.0:
        solid = alpha > 0.5
        dist_in = ndimage.distance_transform_edt(solid).astype(np.float32)
        band_w = 2.0 + 4.0 * float(edge.decontaminate)
        band = solid & (dist_in <= band_w)
        core = solid & (dist_in > band_w)
        s = band_w / 2.0
        core_f = core.astype(np.float32)
        wsum = ndimage.gaussian_filter(core_f, sigma=s).astype(np.float32)
        weighted = rgb * core_f[..., None]
        ref = ndimage.gaussian_filter(weighted, sigma=(s, s, 0)).astype(np.float32)
        ref = ref / np.maximum(wsum, 1e-4)[..., None]
        ramp = np.clip((band_w - dist_in + 1.0) / band_w, 0.0, 1.0).astype(np.float32)
        weight = np.clip(
            float(edge.decontaminate) * band.astype(np.float32) * ramp, 0.0, 1.0
        ).astype(np.float32)
        rgb = rgb * (1.0 - weight[..., None]) + ref * weight[..., None]
        rgb = np.clip(rgb, 0.0, 1.0).astype(np.float32)

    out = np.concatenate([rgb, alpha[..., None]], axis=-1).astype(np.float32)
    return Layer(rgba=out, x=layer.x, y=layer.y)
