"""S2 人像几何放置：预乘 alpha 缩放/旋转，避免透明区垃圾色渗入边缘。"""

from __future__ import annotations

import numpy as np
from PIL import Image

from scripts.core import Layer, UserError, bbox_from_alpha, clip_rgb_hue_preserved
from scripts.params import Placement


def _resize_f(arr: np.ndarray, size: tuple[int, int], resample: Image.Resampling) -> np.ndarray:
    width, height = int(size[0]), int(size[1])
    data = np.ascontiguousarray(arr, dtype=np.float32)
    img = Image.fromarray(data, mode="F")
    resized = img.resize((width, height), resample=resample)
    if resized.size != (width, height):
        raise UserError("缩放失败: 输出尺寸与目标不一致")
    return np.asarray(resized, dtype=np.float32).reshape(height, width)


def _rotate_f(arr: np.ndarray, angle: float) -> np.ndarray:
    data = np.ascontiguousarray(arr, dtype=np.float32)
    img = Image.fromarray(data, mode="F")
    rotated = img.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    return np.asarray(rotated, dtype=np.float32)


def place_portrait(
    portrait_rgba: np.ndarray,
    canvas_size: tuple[int, int],
    placement: Placement,
) -> Layer:
    portrait = np.asarray(portrait_rgba, dtype=np.float32)
    if portrait.ndim != 3 or portrait.shape[-1] != 4:
        raise UserError("人像图必须是 RGBA 四通道")
    bbox = bbox_from_alpha(portrait[..., 3])
    if bbox is None:
        raise UserError("人像图没有有效前景，无法合成")
    bx0, by0, bx1, by1 = bbox
    crop = portrait[by0:by1, bx0:bx1]
    crop_h, crop_w = crop.shape[:2]

    canvas_w, canvas_h = int(canvas_size[0]), int(canvas_size[1])
    target_h = max(1, int(round(placement.height_ratio * canvas_h)))
    scale = target_h / float(crop_h)
    target_w = max(1, int(round(crop_w * scale)))

    rgb = crop[..., :3].astype(np.float32)
    alpha = crop[..., 3].astype(np.float32)
    premul = rgb * alpha[..., None]

    resample = Image.Resampling.LANCZOS
    premul_resized = np.stack(
        [_resize_f(premul[..., c], (target_w, target_h), resample) for c in range(3)],
        axis=-1,
    )
    alpha_resized = _resize_f(alpha, (target_w, target_h), resample)

    if placement.rotate_deg != 0.0:
        premul_resized = np.stack(
            [_rotate_f(premul_resized[..., c], placement.rotate_deg) for c in range(3)],
            axis=-1,
        )
        alpha_resized = _rotate_f(alpha_resized, placement.rotate_deg)

    alpha_out = np.clip(alpha_resized, 0.0, 1.0).astype(np.float32)
    denom = np.maximum(alpha_out, 1e-6)
    rgb_out = premul_resized / denom[..., None]
    rgb_out[alpha_out <= 1e-6] = 0.0
    rgb_out = clip_rgb_hue_preserved(rgb_out)

    if placement.flip_horizontal:
        rgb_out = rgb_out[:, ::-1]
        alpha_out = alpha_out[:, ::-1]

    sprite = np.ascontiguousarray(
        np.concatenate([rgb_out, alpha_out[..., None]], axis=-1), dtype=np.float32
    )
    final_h, final_w = sprite.shape[:2]
    x = int(round(placement.center_x * canvas_w - final_w / 2.0))
    y = int(round(placement.bottom_y * canvas_h - final_h))
    return Layer(rgba=sprite, x=x, y=y)
