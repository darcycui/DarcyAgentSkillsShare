from pathlib import Path

import pytest

from scripts.params import (
    ComposePlan, DEFAULT_PLAN, PlanError, load_plan, parse_plan, plan_to_dict,
)


def test_default_plan_values_match_design() -> None:
    plan = DEFAULT_PLAN
    assert plan.scene is None
    assert plan.skin.protect == pytest.approx(0.35)
    assert plan.reflection.squash == pytest.approx(0.6)
    assert plan.portrait_adjust.dof_focus_y == pytest.approx(0.25)
    assert plan.portrait_adjust.dof_range == pytest.approx(0.5)
    assert plan.light_wrap.strength == pytest.approx(0.2)
    assert plan.rim_light.strength == pytest.approx(0.3)
    assert plan.relight.enabled is False and plan.relight.strength == 0.0
    assert plan.contact_shadow.enabled is False
    assert not hasattr(plan.contact_shadow, "width_ratio")
    assert not hasattr(plan.cast_shadow, "color")
    assert not hasattr(plan.light_wrap, "color")


def test_parse_empty_plan_is_defaults_without_scene() -> None:
    plan, warnings = parse_plan({})
    assert plan == DEFAULT_PLAN and plan.scene is None and warnings == []


def test_parse_full_scene_and_roundtrip() -> None:
    data = {
        "version": 1,
        "scene": {
            "surface": "ground", "horizon_y": 0.45, "occlusion_clear": True,
            "scale_reference": {"head_y": 0.2, "feet_y": 0.8, "relative_height": 1.1},
        },
        "placement": {"center_x": 0.3, "bottom_y": 0.9, "height_ratio": 0.55, "rotate_deg": -2.0},
        "skin": {"protect": 0.5, "temperature": 10.0},
        "ambient": {"strength": 0.2, "color": "#112233", "shadows_strength": 0.1},
        "reflection": {"enabled": True, "squash": 0.5, "surface_rect": [0.1, 0.6, 0.9, 1.0]},
        "atmosphere": {"strength": 0.3, "gradient": -0.4},
        "contact_shadow": {"enabled": True, "opacity": 0.4},
        "notes": "台阶前",
    }
    plan, warnings = parse_plan(data)
    assert warnings == []
    scene = plan.scene
    assert scene is not None and scene.surface == "ground" and scene.horizon_y == pytest.approx(0.45)
    assert scene.occlusion_clear is True and scene.scale_reference is not None
    assert scene.scale_reference.relative_height == pytest.approx(1.1)
    assert plan.placement.rotate_deg == pytest.approx(-2.0)
    assert plan.skin.protect == pytest.approx(0.5)
    assert plan.ambient.color == pytest.approx((0x11 / 255, 0x22 / 255, 0x33 / 255))
    assert plan.reflection.surface_rect == pytest.approx((0.1, 0.6, 0.9, 1.0))
    assert plan.atmosphere.gradient == pytest.approx(-0.4)
    dump = plan_to_dict(plan)
    assert dump["version"] == 1 and dump["scene"]["surface"] == "ground"
    assert dump["ambient"]["color"] == "#112233"
    assert dump["reflection"]["surface_rect"] == pytest.approx([0.1, 0.6, 0.9, 1.0])
    assert dump["skin"]["protect"] == pytest.approx(0.5)
    plan2, warnings2 = parse_plan(dump)
    assert warnings2 == [] and plan2 == plan


def test_parse_clamps_out_of_range_with_chinese_warnings() -> None:
    data = {
        "placement": {"rotate_deg": 45},
        "portrait_adjust": {"exposure_ev": 9, "gamma": 0.1, "hue_shift": 100},
        "skin": {"protect": 2},
        "reflection": {"squash": 5},
        "atmosphere": {"gradient": -9},
    }
    plan, warnings = parse_plan(data)
    assert plan.placement.rotate_deg == pytest.approx(10.0)
    assert plan.portrait_adjust.exposure_ev == pytest.approx(2.0)
    assert plan.portrait_adjust.gamma == pytest.approx(0.5)
    assert plan.portrait_adjust.hue_shift == pytest.approx(30.0)
    assert plan.skin.protect == pytest.approx(1.0)
    assert plan.reflection.squash == pytest.approx(1.0)
    assert plan.atmosphere.gradient == pytest.approx(-1.0)
    assert len(warnings) >= 6
    assert all("限制" in w for w in warnings)


@pytest.mark.parametrize("data, keyword", [
    ({"foo": 1}, "未知"),
    ({"portrait_adjust": {"bar": 1}}, "未知"),
    ({"portrait_adjust": {"exposure_ev": True}}, "类型"),
    ({"contact_shadow": {"enabled": 1}}, "类型"),
    ({"scene": {"surface": "ceiling", "occlusion_clear": True}}, "scene.surface"),
    ({"scene": {"surface": "wall", "occlusion_clear": "yes"}}, "类型"),
    ({"ambient": {"color": "#GG0000"}}, "颜色"),
    ({"reflection": {"surface_rect": [0.5, 0.0, 0.4, 1.0]}}, "surface_rect"),
    ({"reflection": {"surface_rect": [0.1, 0.2, 0.3]}}, "surface_rect"),
    ({"reflection": {"surface_rect": [0.1, 0.2, 0.3, "x"]}}, "surface_rect"),
    ({"scene": {"surface": "ground", "scale_reference": {"head_y": 0.8, "feet_y": 0.2}}}, "scale_reference"),
    ({"version": 2}, "版本"),
])
def test_parse_rejects_invalid_values(data: object, keyword: str) -> None:
    with pytest.raises(PlanError, match=keyword):
        parse_plan(data)


def test_parse_ground_without_horizon_and_missing_occlusion_are_kept_for_gate() -> None:
    plan, warnings = parse_plan({"scene": {"surface": "ground"}})
    assert warnings == []
    assert plan.scene is not None
    assert plan.scene.horizon_y is None
    assert plan.scene.occlusion_clear is False


def test_parse_horizon_and_scene_numeric_clamp() -> None:
    plan, warnings = parse_plan({"scene": {"surface": "ground", "horizon_y": 3, "occlusion_clear": True}})
    assert plan.scene is not None and plan.scene.horizon_y == pytest.approx(1.0)
    assert any("horizon_y" in w for w in warnings)


def test_load_plan_bad_json_raises_plan_error(tmp_path: Path) -> None:
    bad = tmp_path / "坏方案.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(PlanError, match="JSON"):
        load_plan(bad)
    arr = tmp_path / "数组.json"
    arr.write_text("[]", encoding="utf-8")
    with pytest.raises(PlanError, match="JSON"):
        load_plan(arr)
