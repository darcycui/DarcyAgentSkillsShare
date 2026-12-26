"""S0 场景几何门禁：按透视与遮挡规则校验方案，不抛异常、不写文件。"""

from __future__ import annotations

from scripts.params import ComposePlan, SceneGuide


def suggest_height_ratio(scene: SceneGuide, bottom_y: float) -> float | None:
    if scene.horizon_y is None or scene.scale_reference is None:
        return None
    horizon_y = float(scene.horizon_y)
    ref = scene.scale_reference
    denominator = float(ref.feet_y) - horizon_y
    if denominator <= 0.0:
        return None
    return float(ref.relative_height * (float(bottom_y) - horizon_y) / denominator)


def check_scene(plan: ComposePlan) -> list[str]:
    errors: list[str] = []
    scene = plan.scene
    if scene is None:
        errors.append(
            "缺少 scene 场景几何信息（surface/horizon_y/occlusion_clear），无法确认透视关系"
        )
        return errors

    placement = plan.placement

    if scene.surface not in ("ground", "wall", "none"):
        errors.append(
            f"scene.surface 非法: {scene.surface!r}，必须是 ground/wall/none"
        )

    horizon_y = scene.horizon_y
    if horizon_y is not None and not (0.0 <= float(horizon_y) <= 1.0):
        errors.append(
            f"scene.horizon_y={horizon_y} 超出范围 [0, 1]（应为画面高度比例）"
        )
    if scene.surface == "ground" and horizon_y is None:
        errors.append("地面场景缺少 scene.horizon_y（地平线/视平线高度）")

    if horizon_y is not None and float(placement.bottom_y) <= float(horizon_y) + 0.03:
        threshold = float(horizon_y) + 0.03
        errors.append(
            f"人像脚底 bottom_y={float(placement.bottom_y):.3f} 不低于地平线 "
            f"horizon_y+0.03={threshold:.3f}，会显得站在地平线以上/悬空"
        )

    if scene.occlusion_clear is not True:
        errors.append(
            "摆放区存在前景遮挡或未确认无遮挡（scene.occlusion_clear 必须为 true）；"
            "本技能不支持遮挡穿插，请换位置或换图"
        )

    ref = scene.scale_reference
    if ref is not None:
        ref_valid = True
        if not (0.0 <= float(ref.head_y) <= 1.0) or not (0.0 <= float(ref.feet_y) <= 1.0):
            errors.append(
                f"scene.scale_reference 的 head_y/feet_y 必须在 [0, 1] 内"
                f"（head_y={ref.head_y}, feet_y={ref.feet_y}）"
            )
            ref_valid = False
        if float(ref.feet_y) <= float(ref.head_y):
            errors.append(
                f"scene.scale_reference 需满足 feet_y > head_y"
                f"（head_y={ref.head_y}, feet_y={ref.feet_y}）"
            )
            ref_valid = False
        if not (0.5 <= float(ref.relative_height) <= 1.5):
            errors.append(
                f"scene.scale_reference.relative_height={ref.relative_height} "
                f"超出范围 [0.5, 1.5]"
            )
            ref_valid = False
        if ref_valid and horizon_y is not None:
            expected = suggest_height_ratio(scene, float(placement.bottom_y))
            if expected is not None and (
                expected <= 0.0
                or abs(float(placement.height_ratio) - expected) / expected > 0.25
            ):
                errors.append(
                    f"人像高度 height_ratio={float(placement.height_ratio):.3f} "
                    f"与参考人物推导尺度 expected={expected:.3f} 偏差超过 25%"
                )

    if scene.surface == "none" and (
        plan.contact_shadow.enabled
        or plan.cast_shadow.enabled
        or plan.reflection.enabled
    ):
        errors.append(
            "无承托面场景（surface=none）不能开启接触阴影、投射阴影或倒影"
        )

    return errors


def scene_warnings(plan: ComposePlan) -> list[str]:
    warnings: list[str] = []
    scene = plan.scene
    if scene is not None and scene.surface == "wall" and plan.reflection.enabled:
        warnings.append("墙面场景开启倒影可能不符合真实透视，请确认或关闭倒影")
    return warnings
