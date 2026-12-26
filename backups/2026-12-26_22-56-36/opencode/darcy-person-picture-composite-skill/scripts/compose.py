"""S13 合成编排：线性光图层合成、S1~S14 固定顺序流水线、CLI 与质检报告。"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from scripts.core import (
    Layer, ShadowLayers, UserError, build_output_path, clip_rgb_hue_preserved,
    color_context, default_output_dir, linear_to_srgb, save_png_atomic,
    sha256_file, srgb_to_linear, validate_background_file, validate_portrait_file,
)
from scripts.inspect_images import parse_roi_text
from scripts.params import ComposePlan, load_plan, plan_to_dict
from scripts.quality import evaluate_match
from scripts.scene import check_scene, scene_warnings  # check_scene 供任务 19 使用
from scripts.stages.ambient import apply_ambient
from scripts.stages.atmosphere import apply_atmosphere
from scripts.stages.background import apply_background_grade
from scripts.stages.color import apply_color
from scripts.stages.edges import apply_edges
from scripts.stages.lighting_edges import apply_lighting_edges
from scripts.stages.placement import place_portrait
from scripts.stages.relight import apply_relight
from scripts.stages.shadows import build_shadow_layers
from scripts.stages.skin import apply_skin
from scripts.stages.texture import apply_texture
from scripts.stages.tone import apply_tone


def _roi_mask(
    canvas_hw: tuple[int, int], roi: tuple[float, float, float, float] | None
) -> np.ndarray | None:
    if roi is None:
        return None
    height, width = int(canvas_hw[0]), int(canvas_hw[1])
    x0, y0, x1, y1 = (float(v) for v in roi)
    mask = np.zeros((height, width), dtype=bool)
    px0 = max(0, min(width, int(round(x0 * width))))
    py0 = max(0, min(height, int(round(y0 * height))))
    px1 = max(0, min(width, int(round(x1 * width))))
    py1 = max(0, min(height, int(round(y1 * height))))
    if px1 > px0 and py1 > py0:
        mask[py0:py1, px0:px1] = True
    return mask


def _paste_alpha(
    alpha: np.ndarray, x: int, y: int, canvas_hw: tuple[int, int]
) -> np.ndarray:
    canvas_h, canvas_w = int(canvas_hw[0]), int(canvas_hw[1])
    out = np.zeros((canvas_h, canvas_w), dtype=np.float32)
    src = np.asarray(alpha, dtype=np.float32)
    sh, sw = src.shape[:2]
    x = int(x)
    y = int(y)
    dx0 = max(0, x)
    dy0 = max(0, y)
    dx1 = min(canvas_w, x + sw)
    dy1 = min(canvas_h, y + sh)
    if dx1 <= dx0 or dy1 <= dy0:
        return out
    sx0 = dx0 - x
    sy0 = dy0 - y
    out[dy0:dy1, dx0:dx1] = src[sy0:sy0 + (dy1 - dy0), sx0:sx0 + (dx1 - dx0)]
    return out


def _paste_rgb(
    rgb: np.ndarray, x: int, y: int, canvas_hw: tuple[int, int]
) -> np.ndarray:
    canvas_h, canvas_w = int(canvas_hw[0]), int(canvas_hw[1])
    out = np.zeros((canvas_h, canvas_w, 3), dtype=np.float32)
    src = np.asarray(rgb, dtype=np.float32)
    sh, sw = src.shape[:2]
    x = int(x)
    y = int(y)
    dx0 = max(0, x)
    dy0 = max(0, y)
    dx1 = min(canvas_w, x + sw)
    dy1 = min(canvas_h, y + sh)
    if dx1 <= dx0 or dy1 <= dy0:
        return out
    sx0 = dx0 - x
    sy0 = dy0 - y
    out[dy0:dy1, dx0:dx1] = src[sy0:sy0 + (dy1 - dy0), sx0:sx0 + (dx1 - dx0)]
    return out


def _local_slices(
    x: int, y: int, src_h: int, src_w: int, canvas_hw: tuple[int, int]
) -> tuple[slice, slice, slice, slice] | None:
    canvas_h, canvas_w = int(canvas_hw[0]), int(canvas_hw[1])
    x = int(x)
    y = int(y)
    dx0 = max(0, x)
    dy0 = max(0, y)
    dx1 = min(canvas_w, x + src_w)
    dy1 = min(canvas_h, y + src_h)
    if dx1 <= dx0 or dy1 <= dy0:
        return None
    sx0 = dx0 - x
    sy0 = dy0 - y
    return (
        slice(dy0, dy1),
        slice(dx0, dx1),
        slice(sy0, sy0 + (dy1 - dy0)),
        slice(sx0, sx0 + (dx1 - dx0)),
    )


def compose_layers(
    background_rgb: np.ndarray, layer: Layer, shadows: ShadowLayers
) -> np.ndarray:
    bg = np.asarray(background_rgb, dtype=np.float32)
    height, width = bg.shape[:2]
    canvas_hw = (height, width)
    bg_lin = srgb_to_linear(bg).astype(np.float32)

    if shadows.attenuation is not None:
        field = shadows.attenuation
        atten = np.asarray(field.atten, dtype=np.float32)
        region = _local_slices(
            field.x, field.y, atten.shape[0], atten.shape[1], canvas_hw
        )
        if region is not None:
            dy, dx, sy, sx = region
            att_local = np.clip(atten[sy, sx], 0.0, 1.0)
            bg_lin[dy, dx] *= (1.0 - att_local)[..., None]

    if shadows.reflection is not None:
        ref = shadows.reflection
        ref_rgba = np.asarray(ref.rgba, dtype=np.float32)
        region = _local_slices(
            ref.x, ref.y, ref_rgba.shape[0], ref_rgba.shape[1], canvas_hw
        )
        if region is not None:
            dy, dx, sy, sx = region
            a_ref = np.clip(ref_rgba[sy, sx, 3], 0.0, 1.0)[..., None]
            ref_lin = srgb_to_linear(ref_rgba[sy, sx, :3])
            view = bg_lin[dy, dx]
            view *= 1.0 - a_ref
            view += ref_lin * a_ref

    layer_rgba = np.asarray(layer.rgba, dtype=np.float32)
    region = _local_slices(
        layer.x, layer.y, layer_rgba.shape[0], layer_rgba.shape[1], canvas_hw
    )
    if region is not None:
        dy, dx, sy, sx = region
        a_layer = np.clip(layer_rgba[sy, sx, 3], 0.0, 1.0)[..., None]
        layer_lin = srgb_to_linear(layer_rgba[sy, sx, :3])
        view = bg_lin[dy, dx]
        view *= 1.0 - a_layer
        view += layer_lin * a_layer

    out = linear_to_srgb(bg_lin)
    return clip_rgb_hue_preserved(out).astype(np.float32)


def compose_pixels(
    portrait: np.ndarray,
    background: np.ndarray,
    plan: ComposePlan,
    seed: int = 0,
    roi: tuple[float, float, float, float] | None = None,
) -> dict:
    b1 = apply_background_grade(background, plan.background_grade)
    mask = _roi_mask(b1.shape[:2], roi)
    context = color_context(b1, mask=mask)
    placed_before = place_portrait(
        portrait, (b1.shape[1], b1.shape[0]), plan.placement
    )

    layer = apply_tone(placed_before, plan.portrait_adjust)
    layer = apply_color(layer, plan.portrait_adjust, skin_protect=plan.skin.protect)
    layer = apply_skin(layer, plan.skin)
    layer = apply_ambient(layer, plan.ambient, context)
    layer = apply_relight(layer, plan.relight)
    layer = apply_atmosphere(layer, plan.atmosphere, context)
    layer = apply_edges(layer, plan.edge)
    layer = apply_texture(layer, plan.portrait_adjust, seed=seed)
    layer = apply_lighting_edges(
        layer, plan.light_wrap, plan.rim_light, b1, context
    )
    shadows = build_shadow_layers(
        layer,
        (b1.shape[1], b1.shape[0]),
        plan.contact_shadow,
        plan.cast_shadow,
        plan.reflection,
        context,
    )
    rgb = compose_layers(b1, layer, shadows)
    metrics = evaluate_match(placed_before, layer, b1, rgb, roi=roi)
    return {
        "rgb": rgb,
        "match_metrics": metrics,
        "background": b1,
        "placed_before": placed_before,
        "layer": layer,
        "shadows": shadows,
        "warnings": scene_warnings(plan),
    }


def _write_report(report: dict, report_path: Path) -> None:
    path = Path(report_path)
    tmp_path = path.with_name(path.name + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.replace(tmp_path, path)
    except Exception as exc:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise UserError(f"无法写入报告: {path}（{exc}）") from exc


def compose_images(
    portrait_path: Path,
    background_path: Path,
    plan: ComposePlan,
    output_path: Path | None = None,
    force: bool = False,
    report_path: Path | None = None,
    roi: tuple[float, float, float, float] | None = None,
    seed: int = 0,
) -> dict:
    errors = check_scene(plan)
    if errors:
        raise UserError("场景不兼容，已拒绝合成：" + "；".join(errors))

    portrait_path = Path(portrait_path)
    background_path = Path(background_path)
    portrait_rgba = validate_portrait_file(portrait_path)
    background_rgb = validate_background_file(background_path)
    sha_before = {
        "portrait": sha256_file(portrait_path),
        "background": sha256_file(background_path),
    }

    explicit_output = Path(output_path) if output_path is not None else None
    if explicit_output is not None and explicit_output.exists() and not force:
        raise UserError(
            f"输出文件已存在: {explicit_output}（如需覆盖请使用 --force）"
        )
    out_path = build_output_path(
        portrait_path,
        background_path,
        explicit_output,
        force,
        output_dir=default_output_dir(),
    )
    resolved_out = os.path.normcase(str(out_path.resolve()))
    if resolved_out in (
        os.path.normcase(str(portrait_path.resolve())),
        os.path.normcase(str(background_path.resolve())),
    ):
        raise UserError("输出路径不能与输入人像或背景图相同，请更换输出路径")

    result = compose_pixels(portrait_rgba, background_rgb, plan, seed=seed, roi=roi)
    rgb = result["rgb"]
    save_png_atomic(rgb, out_path)

    sha_after = {
        "portrait": sha256_file(portrait_path),
        "background": sha256_file(background_path),
    }
    if sha_after != sha_before:
        raise UserError("原图在合成过程中发生变化，已中止，请检查磁盘或权限")

    warnings = list(result["warnings"]) + list(result["match_metrics"]["warnings"])
    out_resolved = str(out_path.resolve())
    report = {
        "output": out_resolved,
        "applied": plan_to_dict(plan),
        "match_metrics": result["match_metrics"],
        "input_sha256": sha_before,
        "warnings": warnings,
    }
    if report_path is not None:
        _write_report(report, Path(report_path))

    return {
        "output": out_resolved,
        "match_metrics": result["match_metrics"],
        "warnings": warnings,
        "size": (int(rgb.shape[1]), int(rgb.shape[0])),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="compose.py",
        description="将透明底人像 A 自然合成到场景图 B（必须提供包含 scene 的方案 JSON）。",
    )
    parser.add_argument("--portrait", required=True, help="透明底人像 PNG（A）路径")
    parser.add_argument("--background", required=True, help="背景图（B）路径")
    parser.add_argument("--plan", default=None, help="方案 JSON 路径（必须包含 scene）")
    parser.add_argument("--output", default=None, help="输出 PNG 路径")
    parser.add_argument("--report", default=None, help="质检报告 JSON 路径")
    parser.add_argument("--roi", default=None, help="背景参考区域 x0,y0,x1,y1（归一化 0~1）")
    parser.add_argument("--force", action="store_true", help="覆盖已有输出（仅在用户明确同意时使用）")
    parser.add_argument("--seed", type=int, default=0, help="颗粒随机种子")
    args = parser.parse_args(argv)

    if not args.plan:
        print("错误: 缺少 --plan 参数：必须提供包含 scene 场景信息的方案 JSON 文件")
        return 1

    try:
        plan, plan_warnings = load_plan(Path(args.plan))
        roi = parse_roi_text(args.roi) if args.roi is not None else None
        output_arg = Path(args.output) if args.output else None
        report_arg = Path(args.report) if args.report else None
        result = compose_images(
            Path(args.portrait),
            Path(args.background),
            plan,
            output_arg,
            force=args.force,
            report_path=report_arg,
            roi=roi,
            seed=args.seed,
        )
        for warning in plan_warnings:
            print(f"警告: {warning}")
        for warning in result["warnings"]:
            print(f"警告: {warning}")
        print(f"已保存: {result['output']}")
        width, height = result["size"]
        print(f"尺寸: {width}×{height}")
        after = result["match_metrics"]["after"]
        print(
            "质检摘要（仅供参考）: "
            f"调后亮度差 ΔL*={after['delta_l']:.2f}，"
            f"对比度差 Δstd={after['delta_std']:.2f}，"
            f"饱和度差 Δchroma={after['delta_chroma']:.2f}，"
            f"色温差 Δb*={after['delta_b']:.2f}"
        )
        return 0
    except UserError as exc:
        print(f"错误: {exc}")
        return 1
    except OSError as exc:
        print(f"错误: 无法读写文件: {exc}")
        return 1


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    raise SystemExit(main())
