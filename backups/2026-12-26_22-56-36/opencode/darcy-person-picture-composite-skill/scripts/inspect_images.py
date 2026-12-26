"""图片分析与调参建议 CLI：复用 quality.compute_stats，只读不写文件。"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from scripts import quality
from scripts.core import (
    UserError, bbox_from_alpha, color_context, rgb_to_hex, validate_background_file,
    validate_portrait_file,
)


def parse_roi_text(text: str) -> tuple[float, float, float, float]:
    parts = [part.strip() for part in str(text).split(",")]
    if len(parts) != 4:
        raise UserError(f"ROI 参数非法: 需要 4 个数字 x0,y0,x1,y1（收到 {text!r}）")
    try:
        x0, y0, x1, y1 = (float(part) for part in parts)
    except ValueError as exc:
        raise UserError(f"ROI 参数非法: 无法解析为数字（收到 {text!r}）") from exc
    if not all(math.isfinite(v) for v in (x0, y0, x1, y1)):
        raise UserError(f"ROI 参数非法: 数值必须有限（收到 {text!r}）")
    if not (0.0 <= x0 < x1 <= 1.0 and 0.0 <= y0 < y1 <= 1.0):
        raise UserError(
            f"ROI 参数非法: 需满足 0<=x0<x1<=1 且 0<=y0<y1<=1（收到 {text!r}）"
        )
    return (x0, y0, x1, y1)


def _clip(value: float, low: float, high: float) -> float:
    return float(min(high, max(low, float(value))))


def _roi_bounds(
    roi: tuple[float, float, float, float], width: int, height: int
) -> tuple[int, int, int, int]:
    x0, y0, x1, y1 = (float(v) for v in roi)
    x0p = max(0, min(width, int(round(x0 * width))))
    y0p = max(0, min(height, int(round(y0 * height))))
    x1p = max(0, min(width, int(round(x1 * width))))
    y1p = max(0, min(height, int(round(y1 * height))))
    if x1p <= x0p or y1p <= y0p:
        raise UserError("ROI 参数非法: 裁剪区域为空")
    return (x0p, y0p, x1p, y1p)


def _context_dict(ctx) -> dict:
    return {
        "highlight_color": rgb_to_hex(ctx.highlight_color),
        "shadow_color": rgb_to_hex(ctx.shadow_color),
        "dominant_color": rgb_to_hex(ctx.dominant_color),
    }


def analyze(
    portrait_path: Path,
    background_path: Path,
    roi: tuple[float, float, float, float] | None = None,
) -> dict:
    portrait = validate_portrait_file(Path(portrait_path))
    background = validate_background_file(Path(background_path))

    p_height, p_width = portrait.shape[:2]
    portrait_rgb = portrait[..., :3]
    alpha = portrait[..., 3]
    foreground = alpha >= 0.5
    bbox = bbox_from_alpha(alpha)
    portrait_stats = quality.compute_stats(portrait_rgb, foreground)
    portrait_ctx = color_context(portrait_rgb, mask=foreground)
    portrait_info = {
        "width": int(p_width),
        "height": int(p_height),
        "bbox": None if bbox is None else [int(v) for v in bbox],
        "foreground_ratio": float(foreground.mean()),
        "stats": portrait_stats,
        "color_context": _context_dict(portrait_ctx),
    }

    b_height, b_width = background.shape[:2]
    bg_stats = quality.compute_stats(background)
    roi_stats = None
    bg_ctx = None
    roi_value: list[float] | None = None
    if roi is not None:
        x0p, y0p, x1p, y1p = _roi_bounds(roi, b_width, b_height)
        crop = background[y0p:y1p, x0p:x1p]
        roi_stats = quality.compute_stats(crop)
        roi_mask = np.zeros((b_height, b_width), dtype=bool)
        roi_mask[y0p:y1p, x0p:x1p] = True
        bg_ctx = color_context(background, mask=roi_mask)
        roi_value = [float(v) for v in roi]
    else:
        bg_ctx = color_context(background)
    background_info = {
        "width": int(b_width),
        "height": int(b_height),
        "stats": bg_stats,
        "roi_stats": roi_stats,
        "roi": roi_value,
        "color_context": _context_dict(bg_ctx),
    }

    target = roi_stats if roi_stats is not None else bg_stats
    a = portrait_stats
    d_l = float(a["luminance_l"] - target["luminance_l"])
    d_contrast = float(a["contrast_l"] - target["contrast_l"])
    d_chroma = float(a["saturation_chroma"] - target["saturation_chroma"])
    d_b = float(a["warmth_b"] - target["warmth_b"])

    suggestions: dict[str, object] = {
        "exposure_ev": _clip(-0.02 * d_l, -1.5, 1.5),
        "contrast": _clip(-0.015 * d_contrast, -0.5, 0.5),
        "saturation": _clip(-0.02 * d_chroma, -0.5, 0.5),
        "temperature": _clip(-3.0 * d_b, -60.0, 60.0),
        "highlights": _clip(0.02 * d_l, -0.3, 0.3),
        "shadows": _clip(-0.02 * d_l, -0.3, 0.3),
        "blacks": _clip(0.015 * d_contrast, -0.3, 0.3),
        "sharpness": _clip(
            0.5 * (target["sharpness"] - a["sharpness"])
            / (target["sharpness"] + a["sharpness"] + 1e-6),
            -0.5,
            0.5,
        ),
        "grain_strength": _clip(
            2.0 * (target["noise"] - a["noise"]), 0.0, 1.0
        ),
        "ambient_color": rgb_to_hex(bg_ctx.highlight_color),
        "ambient_shadows_color": rgb_to_hex(bg_ctx.shadow_color),
        "light_wrap_color": rgb_to_hex(bg_ctx.highlight_color),
        "atmosphere_color": rgb_to_hex(bg_ctx.dominant_color),
    }
    skin_lab = a.get("skin_lab")
    if skin_lab is not None:
        skin_l = float(skin_lab[0])
        skin_chroma = float(math.hypot(float(skin_lab[1]), float(skin_lab[2])))
        suggestions["skin_luminance"] = _clip(
            (target["luminance_l"] - skin_l) / 100.0 * 0.6, -0.3, 0.3
        )
        suggestions["skin_saturation"] = _clip(
            (target["saturation_chroma"] - skin_chroma) / 100.0, -0.5, 0.5
        )
    else:
        suggestions["skin_luminance"] = 0.0
        suggestions["skin_saturation"] = 0.0

    return {
        "portrait": portrait_info,
        "background": background_info,
        "suggestions": suggestions,
    }


def _fmt_stats(stats: dict) -> str:
    return (
        f"L*={stats['luminance_l']:.1f}, 对比={stats['contrast_l']:.1f}, "
        f"彩度={stats['saturation_chroma']:.1f}, 色温b*={stats['warmth_b']:.1f}, "
        f"清晰度={stats['sharpness']:.4f}, 噪声={stats['noise']:.4f}, "
        f"肤色占比={stats['skin_ratio']:.1%}"
    )


def format_summary(result: dict) -> str:
    portrait = result["portrait"]
    background = result["background"]
    suggestions = result["suggestions"]
    lines = [
        "=== 图片分析摘要 ===",
        (
            f"人像: {portrait['width']}x{portrait['height']}，"
            f"前景占比 {portrait['foreground_ratio']:.1%}，"
            f"包围盒 {portrait['bbox']}"
        ),
        f"  人像统计: {_fmt_stats(portrait['stats'])}",
        f"  人像亮部色 {portrait['color_context']['highlight_color']}，"
        f"暗部色 {portrait['color_context']['shadow_color']}，"
        f"主色 {portrait['color_context']['dominant_color']}",
        f"背景: {background['width']}x{background['height']}",
    ]
    if background.get("roi") is not None and background.get("roi_stats") is not None:
        lines.append(f"  ROI {background['roi']} 统计: {_fmt_stats(background['roi_stats'])}")
        lines.append(
            f"  ROI 亮部色 {background['color_context']['highlight_color']}，"
            f"暗部色 {background['color_context']['shadow_color']}，"
            f"主色 {background['color_context']['dominant_color']}"
        )
    else:
        lines.append(f"  背景统计: {_fmt_stats(background['stats'])}")
        lines.append(
            f"  背景亮部色 {background['color_context']['highlight_color']}，"
            f"暗部色 {background['color_context']['shadow_color']}，"
            f"主色 {background['color_context']['dominant_color']}"
        )
    lines.append("调参建议（初始估计，仅供参考，请结合视觉判断微调）：")
    ordered_keys = [
        "exposure_ev", "contrast", "saturation", "temperature", "highlights",
        "shadows", "blacks", "sharpness", "grain_strength", "ambient_color",
        "ambient_shadows_color", "light_wrap_color", "atmosphere_color",
        "skin_luminance", "skin_saturation",
    ]
    for key in ordered_keys:
        if key in suggestions:
            value = suggestions[key]
            if isinstance(value, float):
                lines.append(f"  {key}: {value:.3f}")
            else:
                lines.append(f"  {key}: {value}")
    lines.append("  light_wrap_color 仅供参考，实际由 S11 采样背景局部；光向/角度/阴影几何须由 AI 看图决定。")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="inspect_images.py", description="分析人像 A 与背景 B 并给出调参建议（只读）。"
    )
    parser.add_argument("portrait", help="透明底人像 PNG（A）路径")
    parser.add_argument("background", help="背景图（B）路径")
    parser.add_argument("--roi", default=None, help="背景参考区域 x0,y0,x1,y1（归一化 0~1）")
    parser.add_argument("--json", action="store_true", dest="as_json", help="输出 JSON")
    args = parser.parse_args(argv)
    try:
        roi = parse_roi_text(args.roi) if args.roi is not None else None
        result = analyze(Path(args.portrait), Path(args.background), roi)
        if args.as_json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(format_summary(result))
        return 0
    except UserError as exc:
        print(f"错误: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
