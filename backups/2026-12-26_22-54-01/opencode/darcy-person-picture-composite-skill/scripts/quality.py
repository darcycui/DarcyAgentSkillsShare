"""S14 只读质检指标：compute_stats 为全项目唯一定义。"""

from __future__ import annotations

import numpy as np
from scipy import ndimage

from scripts.core import (
    Layer, UserError, bbox_from_alpha, rgb_to_lab, skin_mask,
)

DEFAULT_THRESHOLDS: dict[str, float] = {
    "delta_l_abs_max": 8.0,
    "delta_std_abs_max": 8.0,
    "delta_chroma_abs_max": 12.0,
    "delta_b_abs_max": 8.0,
    "sharpness_ratio_min": 0.5,
    "sharpness_ratio_max": 2.0,
    "noise_ratio_min": 0.5,
    "noise_ratio_max": 2.0,
    "halo_index_abs_max": 6.0,
    "fringe_chroma_abs_max": 10.0,
    "skin_shift_delta_e_max": 8.0,
}


def _normalize_rgb(rgb: np.ndarray) -> np.ndarray:
    arr = np.asarray(rgb, dtype=np.float32)
    if arr.ndim == 2:
        arr = arr[..., None]
    if arr.ndim == 3 and arr.shape[-1] == 1:
        arr = np.repeat(arr, 3, axis=-1)
    elif arr.ndim == 3 and arr.shape[-1] > 3:
        arr = arr[..., :3]
    return arr


def _empty_stats() -> dict:
    return {
        "luminance_l": 0.0,
        "contrast_l": 0.0,
        "saturation_chroma": 0.0,
        "warmth_b": 0.0,
        "sharpness": 0.0,
        "noise": 0.0,
        "mean_rgb": [0.0, 0.0, 0.0],
        "skin_ratio": 0.0,
        "skin_lab": None,
        "skin_rgb": None,
    }


def compute_stats(rgb: np.ndarray, mask: np.ndarray | None = None) -> dict:
    arr = _normalize_rgb(rgb)
    height, width = arr.shape[:2]
    full_shape = (height, width)
    selected: np.ndarray | None = None
    if mask is None:
        selected_count = height * width
    else:
        m = np.asarray(mask)
        if m.shape != full_shape:
            raise UserError("统计蒙版尺寸与图片不一致")
        sel_bool = m if m.dtype == np.bool_ else (m > 0.5)
        if not sel_bool.any():
            return _empty_stats()
        if sel_bool.all():
            selected_count = height * width
        else:
            rows = np.flatnonzero(sel_bool.any(axis=1))
            cols = np.flatnonzero(sel_bool.any(axis=0))
            y0, y1 = int(rows[0]), int(rows[-1]) + 1
            x0, x1 = int(cols[0]), int(cols[-1]) + 1
            crop_h, crop_w = y1 - y0, x1 - x0
            if (
                crop_h >= 2
                and crop_w >= 2
                and crop_h * crop_w < 0.85 * height * width
            ):
                arr = arr[y0:y1, x0:x1]
                sel_bool = sel_bool[y0:y1, x0:x1]
            height, width = arr.shape[:2]
            selected_count = int(sel_bool.sum())
            if not bool(sel_bool.all()):
                selected = sel_bool

    lab = rgb_to_lab(arr)
    L = lab[..., 0]
    a = lab[..., 1]
    b = lab[..., 2]
    if selected is None:
        luminance_l = float(L.mean(dtype=np.float64))
        contrast_l = float(L.std(dtype=np.float64))
        chroma = np.sqrt(a * a + b * b)
        saturation_chroma = float(chroma.mean(dtype=np.float64))
        warmth_b = float(b.mean(dtype=np.float64))
    else:
        lab_sel = lab[selected]
        L_sel = lab_sel[:, 0].astype(np.float64)
        a_sel = lab_sel[:, 1].astype(np.float64)
        b_sel = lab_sel[:, 2].astype(np.float64)
        chroma_sel = np.sqrt(a_sel * a_sel + b_sel * b_sel)
        luminance_l = float(L_sel.mean())
        contrast_l = float(L_sel.std())
        saturation_chroma = float(chroma_sel.mean())
        warmth_b = float(b_sel.mean())

    gray = (
        0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
    ).astype(np.float32, copy=False)
    if height >= 2 and width >= 2:
        gy, gx = np.gradient(gray)
        energy = (gx * gx + gy * gy).astype(np.float32, copy=False)
        sharpness = (
            float(energy.mean(dtype=np.float64))
            if selected is None
            else float(energy[selected].mean(dtype=np.float64))
        )
    else:
        sharpness = 0.0
    residual = gray - ndimage.gaussian_filter(gray, sigma=1.0)
    if selected is None:
        noise = float(residual.std(dtype=np.float64))
        mean_rgb = arr.reshape(-1, 3).mean(axis=0, dtype=np.float64)
    else:
        noise = float(residual[selected].std(dtype=np.float64))
        mean_rgb = arr[selected].mean(axis=0, dtype=np.float64)

    skin_full = skin_mask(arr)
    skin_selected = skin_full > 0.3
    if selected is not None:
        skin_selected &= selected
    skin_count = int(np.count_nonzero(skin_selected))
    skin_ratio = float(skin_count / selected_count) if selected_count > 0 else 0.0
    if skin_count > 0:
        skin_lab = [float(v) for v in lab[skin_selected].mean(axis=0)]
        skin_rgb = [float(v) for v in arr[skin_selected].mean(axis=0)]
    else:
        skin_lab = None
        skin_rgb = None

    return {
        "luminance_l": luminance_l,
        "contrast_l": contrast_l,
        "saturation_chroma": saturation_chroma,
        "warmth_b": warmth_b,
        "sharpness": sharpness,
        "noise": noise,
        "mean_rgb": [float(v) for v in mean_rgb],
        "skin_ratio": skin_ratio,
        "skin_lab": skin_lab,
        "skin_rgb": skin_rgb,
    }


def compare_ratio(a: float, b: float) -> float | None:
    a = float(a)
    b = float(b)
    if b < 1e-6:
        return 1.0 if a < 1e-6 else None
    return a / b


def compare_metrics(before: dict, after: dict) -> dict:
    return {
        "delta_l": float(after.get("luminance_l", 0.0) - before.get("luminance_l", 0.0)),
        "delta_std": float(after.get("contrast_l", 0.0) - before.get("contrast_l", 0.0)),
        "delta_chroma": float(
            after.get("saturation_chroma", 0.0) - before.get("saturation_chroma", 0.0)
        ),
        "delta_b": float(after.get("warmth_b", 0.0) - before.get("warmth_b", 0.0)),
        "sharpness_ratio": compare_ratio(
            after.get("sharpness", 0.0), before.get("sharpness", 0.0)
        ),
        "noise_ratio": compare_ratio(
            after.get("noise", 0.0), before.get("noise", 0.0)
        ),
    }


def _delta_vs_background(layer_stats: dict, bg_stats: dict) -> dict:
    return {
        "delta_l": float(layer_stats["luminance_l"] - bg_stats["luminance_l"]),
        "delta_std": float(layer_stats["contrast_l"] - bg_stats["contrast_l"]),
        "delta_chroma": float(
            layer_stats["saturation_chroma"] - bg_stats["saturation_chroma"]
        ),
        "delta_b": float(layer_stats["warmth_b"] - bg_stats["warmth_b"]),
        "sharpness_ratio": compare_ratio(
            layer_stats["sharpness"], bg_stats["sharpness"]
        ),
        "noise_ratio": compare_ratio(layer_stats["noise"], bg_stats["noise"]),
    }


def _local_background(
    background: np.ndarray,
    layer: Layer,
    roi: tuple[float, float, float, float] | None,
) -> np.ndarray:
    height, width = background.shape[:2]
    if roi is not None:
        x0, y0, x1, y1 = roi
        px0 = max(0, min(width, int(round(float(x0) * width))))
        py0 = max(0, min(height, int(round(float(y0) * height))))
        px1 = max(0, min(width, int(round(float(x1) * width))))
        py1 = max(0, min(height, int(round(float(y1) * height))))
        if px1 > px0 and py1 > py0:
            return background[py0:py1, px0:px1]
        return background

    bbox = bbox_from_alpha(layer.rgba[..., 3])
    if bbox is None:
        return background
    bx0, by0, bx1, by1 = bbox
    cx0 = int(layer.x) + bx0
    cy0 = int(layer.y) + by0
    cx1 = int(layer.x) + bx1
    cy1 = int(layer.y) + by1
    pad_x = 0.25 * (cx1 - cx0)
    pad_y = 0.25 * (cy1 - cy0)
    ex0 = max(0, int(np.floor(cx0 - pad_x)))
    ey0 = max(0, int(np.floor(cy0 - pad_y)))
    ex1 = min(width, int(np.ceil(cx1 + pad_x)))
    ey1 = min(height, int(np.ceil(cy1 + pad_y)))
    if ex1 <= ex0 or ey1 <= ey0:
        return background
    return background[ey0:ey1, ex0:ex1]


def _canvas_alpha(layer: Layer, height: int, width: int) -> np.ndarray:
    alpha = np.asarray(layer.rgba[..., 3], dtype=np.float32)
    canvas = np.zeros((height, width), dtype=np.float32)
    ah, aw = alpha.shape[:2]
    lx, ly = int(layer.x), int(layer.y)
    x0 = max(0, lx)
    y0 = max(0, ly)
    x1 = min(width, lx + aw)
    y1 = min(height, ly + ah)
    if x1 > x0 and y1 > y0:
        canvas[y0:y1, x0:x1] = alpha[y0 - ly:y1 - ly, x0 - lx:x1 - lx]
    return canvas


def evaluate_match(
    placed_before: Layer,
    placed_after: Layer,
    background: np.ndarray,
    composite_rgb: np.ndarray,
    roi: tuple[float, float, float, float] | None = None,
) -> dict:
    before_rgba = np.asarray(placed_before.rgba, dtype=np.float32)
    after_rgba = np.asarray(placed_after.rgba, dtype=np.float32)
    if (
        before_rgba.shape != after_rgba.shape
        or int(placed_before.x) != int(placed_after.x)
        or int(placed_before.y) != int(placed_after.y)
    ):
        raise UserError("质检图层几何不一致")

    bg = _normalize_rgb(background)
    composite = _normalize_rgb(composite_rgb)
    height, width = bg.shape[:2]

    before_stats = compute_stats(before_rgba[..., :3], before_rgba[..., 3] >= 0.5)
    after_stats = compute_stats(after_rgba[..., :3], after_rgba[..., 3] >= 0.5)
    bg_crop = _local_background(bg, placed_after, roi)
    bg_stats = compute_stats(bg_crop)

    before_block = _delta_vs_background(before_stats, bg_stats)
    after_block = _delta_vs_background(after_stats, bg_stats)

    ax0 = max(0, int(placed_after.x))
    ay0 = max(0, int(placed_after.y))
    ax1 = min(width, int(placed_after.x) + after_rgba.shape[1])
    ay1 = min(height, int(placed_after.y) + after_rgba.shape[0])
    halo_index = 0.0
    fringe_chroma_index = 0.0
    if ax1 > ax0 and ay1 > ay0:
        margin = 4
        cx0 = max(0, ax0 - margin)
        cy0 = max(0, ay0 - margin)
        cx1 = min(width, ax1 + margin)
        cy1 = min(height, ay1 + margin)
        inside = np.zeros((cy1 - cy0, cx1 - cx0), dtype=bool)
        sx0 = ax0 - int(placed_after.x)
        sy0 = ay0 - int(placed_after.y)
        inside[
            ay0 - cy0:ay1 - cy0, ax0 - cx0:ax1 - cx0
        ] = after_rgba[sy0:sy0 + (ay1 - ay0), sx0:sx0 + (ax1 - ax0), 3] >= 0.5
        if inside.any() and (~inside).any():
            inner_dist = ndimage.distance_transform_edt(inside)
            outer_dist = ndimage.distance_transform_edt(~inside)
            inner_band = inside & (inner_dist <= 3.0)
            outer_band = (~inside) & (outer_dist <= 3.0)
            if inner_band.any() and outer_band.any():
                band_mask = inner_band | outer_band
                pixels = composite[cy0:cy1, cx0:cx1][band_mask]
                band_lab = rgb_to_lab(pixels)
                band_L = band_lab[:, 0].astype(np.float64)
                band_a = band_lab[:, 1].astype(np.float64)
                band_b = band_lab[:, 2].astype(np.float64)
                band_chroma = np.sqrt(band_a * band_a + band_b * band_b)
                inner_sel = inner_band[band_mask]
                halo_index = float(band_L[inner_sel].mean() - band_L[~inner_sel].mean())
                fringe_chroma_index = float(
                    band_chroma[inner_sel].mean() - band_chroma[~inner_sel].mean()
                )

    before_rgb = before_rgba[..., :3]
    after_rgb = after_rgba[..., :3]
    skin_pixels = (before_rgba[..., 3] >= 0.5) & (skin_mask(before_rgb) > 0.3)
    if skin_pixels.any():
        lab_before = rgb_to_lab(before_rgb[skin_pixels])
        lab_after = rgb_to_lab(after_rgb[skin_pixels])
        diff = lab_before.astype(np.float64) - lab_after.astype(np.float64)
        skin_shift_delta_e = float(np.sqrt((diff * diff).sum(axis=1)).mean())
    else:
        skin_shift_delta_e = 0.0

    thr = DEFAULT_THRESHOLDS
    warnings: list[str] = []
    for key, thr_key in (
        ("delta_l", "delta_l_abs_max"),
        ("delta_std", "delta_std_abs_max"),
        ("delta_chroma", "delta_chroma_abs_max"),
        ("delta_b", "delta_b_abs_max"),
    ):
        value = after_block[key]
        if abs(value) > thr[thr_key]:
            warnings.append(
                f"after.{key}={value:.2f} 超过参考阈值 {thr[thr_key]}（仅供参考）"
            )
    for key, min_key, max_key in (
        ("sharpness_ratio", "sharpness_ratio_min", "sharpness_ratio_max"),
        ("noise_ratio", "noise_ratio_min", "noise_ratio_max"),
    ):
        value = after_block[key]
        if value is not None and (value < thr[min_key] or value > thr[max_key]):
            warnings.append(
                f"after.{key}={value:.2f} 超出参考范围 [{thr[min_key]}, {thr[max_key]}]（仅供参考）"
            )
    if abs(halo_index) > thr["halo_index_abs_max"]:
        warnings.append(
            f"halo_index={halo_index:.2f} 超过参考阈值 {thr['halo_index_abs_max']}"
            "（亮边/白边或暗边嫌疑，仅供参考）"
        )
    if abs(fringe_chroma_index) > thr["fringe_chroma_abs_max"]:
        warnings.append(
            f"fringe_chroma_index={fringe_chroma_index:.2f} 超过参考阈值 "
            f"{thr['fringe_chroma_abs_max']}（彩边嫌疑，仅供参考）"
        )
    if abs(skin_shift_delta_e) > thr["skin_shift_delta_e_max"]:
        warnings.append(
            f"skin_shift_delta_e={skin_shift_delta_e:.2f} 超过参考阈值 "
            f"{thr['skin_shift_delta_e_max']}（肤色偏移嫌疑，仅供参考）"
        )

    return {
        "before": before_block,
        "after": after_block,
        "halo_index": halo_index,
        "fringe_chroma_index": fringe_chroma_index,
        "skin_shift_delta_e": skin_shift_delta_e,
        "thresholds": dict(DEFAULT_THRESHOLDS),
        "warnings": warnings,
    }
