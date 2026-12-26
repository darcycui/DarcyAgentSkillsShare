import pytest

from scripts.params import (
    ComposePlan, ContactShadowAdjust, Placement, ReflectionAdjust, SceneGuide,
    ScaleReference, parse_plan,
)
from scripts.scene import check_scene, scene_warnings, suggest_height_ratio


def _scene(**kw):
    base = {"surface": "ground", "horizon_y": 0.4, "occlusion_clear": True}
    base.update(kw)
    return SceneGuide(**base)


def _plan(scene=None, placement=None, **sections):
    return ComposePlan(
        scene=scene, placement=placement or Placement(),
        **sections,
    )


def test_suggest_height_ratio_formula_and_missing_inputs() -> None:
    scene = _scene(scale_reference=ScaleReference(head_y=0.2, feet_y=0.8, relative_height=1.0))
    assert suggest_height_ratio(scene, 0.9) == pytest.approx((0.9 - 0.4) / (0.8 - 0.4))
    scene2 = _scene(scale_reference=ScaleReference(head_y=0.2, feet_y=0.8, relative_height=0.8))
    assert suggest_height_ratio(scene2, 0.9) == pytest.approx(1.0)
    assert suggest_height_ratio(_scene(), 0.9) is None
    assert suggest_height_ratio(SceneGuide(surface="wall", horizon_y=None, occlusion_clear=True), 0.9) is None


def test_valid_ground_scene_with_reference_passes() -> None:
    scene = _scene(scale_reference=ScaleReference(head_y=0.2, feet_y=0.9, relative_height=1.0))
    plan = _plan(scene, Placement(bottom_y=0.92, height_ratio=1.0))
    assert check_scene(plan) == []
    plan_ok, _ = parse_plan({
        "scene": {"surface": "ground", "horizon_y": 0.4, "occlusion_clear": True},
        "placement": {"bottom_y": 0.9, "height_ratio": 0.7},
    })
    assert check_scene(plan_ok) == []


def test_missing_scene_and_ground_missing_horizon_are_rejected() -> None:
    errs = check_scene(ComposePlan())
    assert any("scene" in e for e in errs)
    errs = check_scene(_plan(_scene(horizon_y=None)))
    assert any("horizon_y" in e or "地平线" in e for e in errs)


def test_bottom_above_horizon_is_rejected() -> None:
    plan = _plan(_scene(horizon_y=0.8, occlusion_clear=True), Placement(bottom_y=0.82))
    errs = check_scene(plan)
    assert any("bottom_y" in e and "horizon_y" in e for e in errs)
    below = _plan(_scene(horizon_y=0.4), Placement(bottom_y=0.5))
    assert check_scene(below) == []


def test_occlusion_must_be_explicitly_true() -> None:
    for flag in (False, None):
        plan = _plan(_scene(occlusion_clear=flag))
        errs = check_scene(plan)
        assert any("遮挡" in e and "occlusion_clear" in e for e in errs)
    plan2, _ = parse_plan({"scene": {"surface": "ground", "horizon_y": 0.4}})
    assert any("遮挡" in e for e in check_scene(plan2))


def test_scale_reference_deviation_over_25_percent_is_rejected() -> None:
    ref = ScaleReference(head_y=0.2, feet_y=0.9, relative_height=1.0)
    ok = _plan(_scene(scale_reference=ref), Placement(bottom_y=0.9, height_ratio=1.2))
    assert check_scene(ok) == []
    bad = _plan(_scene(scale_reference=ref), Placement(bottom_y=0.9, height_ratio=1.3))
    errs = check_scene(bad)
    assert any("height_ratio" in e and "25%" in e for e in errs)


def test_bad_scale_reference_values_are_rejected() -> None:
    bad = _plan(_scene(scale_reference=ScaleReference(head_y=0.8, feet_y=0.2, relative_height=1.0)))
    assert any("scale_reference" in e for e in check_scene(bad))
    bad_rel = _plan(_scene(scale_reference=ScaleReference(head_y=0.2, feet_y=0.9, relative_height=3.0)))
    assert any("relative_height" in e for e in check_scene(bad_rel))


def test_none_surface_forbids_shadows_and_reflection() -> None:
    none_scene = _scene(surface="none", horizon_y=None)
    assert check_scene(_plan(none_scene)) == []
    for section in (
        {"contact_shadow": ContactShadowAdjust(enabled=True)},
        {"reflection": ReflectionAdjust(enabled=True)},
    ):
        errs = check_scene(_plan(none_scene, **section))
        assert any("surface=none" in e for e in errs)
    wall_scene = _scene(surface="wall", horizon_y=None)
    wall_plan = _plan(wall_scene, reflection=ReflectionAdjust(enabled=True))
    assert check_scene(wall_plan) == []
    assert any("倒影" in w and "墙面" in w for w in scene_warnings(wall_plan))


def test_unknown_surface_and_out_of_range_horizon_are_rejected() -> None:
    assert any("surface" in e for e in check_scene(_plan(SceneGuide(surface="ceiling", occlusion_clear=True))))
    assert any("horizon_y" in e for e in check_scene(_plan(_scene(horizon_y=1.5))))
