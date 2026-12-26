"""参数模型、方案 JSON 解析/校验/限幅/序列化，以及 scene（场景几何）数据模型。"""

from __future__ import annotations

import dataclasses
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from scripts.core import UserError, parse_hex_color, rgb_to_hex


class PlanError(UserError):
    """方案 JSON 解析或校验错误。"""


@dataclass(frozen=True)
class ScaleReference:
    head_y: float
    feet_y: float
    relative_height: float = 1.0


@dataclass(frozen=True)
class SceneGuide:
    surface: str
    horizon_y: float | None = None
    occlusion_clear: bool = False
    scale_reference: ScaleReference | None = None


@dataclass(frozen=True)
class Placement:
    center_x: float = 0.5
    bottom_y: float = 0.92
    height_ratio: float = 0.6
    flip_horizontal: bool = False
    rotate_deg: float = 0.0


@dataclass(frozen=True)
class PortraitAdjust:
    exposure_ev: float = 0.0
    contrast: float = 0.0
    highlights: float = 0.0
    shadows: float = 0.0
    whites: float = 0.0
    blacks: float = 0.0
    gamma: float = 1.0
    clarity: float = 0.0
    temperature: float = 0.0
    tint: float = 0.0
    saturation: float = 0.0
    vibrance: float = 0.0
    hue_shift: float = 0.0
    sharpness: float = 0.0
    grain_strength: float = 0.0
    grain_size_px: float = 1.5
    dof_blur_px: float = 0.0
    dof_focus_y: float = 0.25
    dof_range: float = 0.5


@dataclass(frozen=True)
class SkinAdjust:
    protect: float = 0.35
    temperature: float = 0.0
    hue_shift: float = 0.0
    saturation: float = 0.0
    luminance: float = 0.0


@dataclass(frozen=True)
class AmbientAdjust:
    strength: float = 0.0
    color: tuple[float, float, float] | None = None
    shadows_strength: float = 0.0
    shadows_color: tuple[float, float, float] | None = None


@dataclass(frozen=True)
class RelightAdjust:
    enabled: bool = False
    angle_deg: float = 0.0
    strength: float = 0.0


@dataclass(frozen=True)
class LightWrapAdjust:
    enabled: bool = False
    strength: float = 0.2
    width_px: float = 16.0


@dataclass(frozen=True)
class AtmosphereAdjust:
    strength: float = 0.0
    color: tuple[float, float, float] | None = None
    gradient: float = 0.0


@dataclass(frozen=True)
class EdgeAdjust:
    feather_px: float = 0.0
    choke_px: float = 0.0
    decontaminate: float = 0.0
    matte_cleanup: float = 0.0


@dataclass(frozen=True)
class ContactShadowAdjust:
    enabled: bool = False
    opacity: float = 0.45
    blur_px: float = 18.0
    offset_y_px: float = 4.0


@dataclass(frozen=True)
class CastShadowAdjust:
    enabled: bool = False
    angle_deg: float = 0.0
    length_ratio: float = 0.8
    opacity: float = 0.35
    blur_px: float = 20.0


@dataclass(frozen=True)
class ReflectionAdjust:
    enabled: bool = False
    opacity: float = 0.25
    length_ratio: float = 0.35
    blur_px: float = 6.0
    fade: float = 0.85
    squash: float = 0.6
    surface_rect: tuple[float, float, float, float] | None = None


@dataclass(frozen=True)
class RimLightAdjust:
    enabled: bool = False
    strength: float = 0.3
    angle_deg: float = 0.0
    width_px: float = 12.0
    color: tuple[float, float, float] | None = None


@dataclass(frozen=True)
class BackgroundGrade:
    exposure_ev: float = 0.0
    contrast: float = 0.0
    saturation: float = 0.0
    temperature: float = 0.0


@dataclass(frozen=True)
class ComposePlan:
    placement: Placement = field(default_factory=Placement)
    portrait_adjust: PortraitAdjust = field(default_factory=PortraitAdjust)
    skin: SkinAdjust = field(default_factory=SkinAdjust)
    ambient: AmbientAdjust = field(default_factory=AmbientAdjust)
    relight: RelightAdjust = field(default_factory=RelightAdjust)
    light_wrap: LightWrapAdjust = field(default_factory=LightWrapAdjust)
    atmosphere: AtmosphereAdjust = field(default_factory=AtmosphereAdjust)
    edge: EdgeAdjust = field(default_factory=EdgeAdjust)
    contact_shadow: ContactShadowAdjust = field(default_factory=ContactShadowAdjust)
    cast_shadow: CastShadowAdjust = field(default_factory=CastShadowAdjust)
    reflection: ReflectionAdjust = field(default_factory=ReflectionAdjust)
    rim_light: RimLightAdjust = field(default_factory=RimLightAdjust)
    background_grade: BackgroundGrade = field(default_factory=BackgroundGrade)
    scene: SceneGuide | None = None
    notes: str = ""


DEFAULT_PLAN = ComposePlan()

# 字段规格：("num", lo, hi) / ("bool",) / ("color",) / ("rect",)
SECTION_SPECS: dict[str, tuple[type, dict[str, tuple]]] = {
    "placement": (
        Placement,
        {
            "center_x": ("num", 0.0, 1.0),
            "bottom_y": ("num", 0.0, 1.0),
            "height_ratio": ("num", 0.05, 1.5),
            "flip_horizontal": ("bool",),
            "rotate_deg": ("num", -10.0, 10.0),
        },
    ),
    "portrait_adjust": (
        PortraitAdjust,
        {
            "exposure_ev": ("num", -2.0, 2.0),
            "contrast": ("num", -1.0, 1.0),
            "highlights": ("num", -1.0, 1.0),
            "shadows": ("num", -1.0, 1.0),
            "whites": ("num", -1.0, 1.0),
            "blacks": ("num", -1.0, 1.0),
            "gamma": ("num", 0.5, 2.0),
            "clarity": ("num", -1.0, 1.0),
            "temperature": ("num", -100.0, 100.0),
            "tint": ("num", -100.0, 100.0),
            "saturation": ("num", -1.0, 1.0),
            "vibrance": ("num", -1.0, 1.0),
            "hue_shift": ("num", -30.0, 30.0),
            "sharpness": ("num", -1.0, 1.0),
            "grain_strength": ("num", 0.0, 1.0),
            "grain_size_px": ("num", 1.0, 4.0),
            "dof_blur_px": ("num", 0.0, 40.0),
            "dof_focus_y": ("num", 0.0, 1.0),
            "dof_range": ("num", 0.0, 1.0),
        },
    ),
    "skin": (
        SkinAdjust,
        {
            "protect": ("num", 0.0, 1.0),
            "temperature": ("num", -50.0, 50.0),
            "hue_shift": ("num", -15.0, 15.0),
            "saturation": ("num", -0.5, 0.5),
            "luminance": ("num", -0.3, 0.3),
        },
    ),
    "ambient": (
        AmbientAdjust,
        {
            "strength": ("num", 0.0, 1.0),
            "color": ("color",),
            "shadows_strength": ("num", 0.0, 1.0),
            "shadows_color": ("color",),
        },
    ),
    "relight": (
        RelightAdjust,
        {
            "enabled": ("bool",),
            "angle_deg": ("num", -180.0, 180.0),
            "strength": ("num", 0.0, 1.0),
        },
    ),
    "light_wrap": (
        LightWrapAdjust,
        {
            "enabled": ("bool",),
            "strength": ("num", 0.0, 1.0),
            "width_px": ("num", 1.0, 60.0),
        },
    ),
    "atmosphere": (
        AtmosphereAdjust,
        {
            "strength": ("num", 0.0, 1.0),
            "color": ("color",),
            "gradient": ("num", -1.0, 1.0),
        },
    ),
    "edge": (
        EdgeAdjust,
        {
            "feather_px": ("num", 0.0, 30.0),
            "choke_px": ("num", 0.0, 20.0),
            "decontaminate": ("num", 0.0, 1.0),
            "matte_cleanup": ("num", 0.0, 1.0),
        },
    ),
    "contact_shadow": (
        ContactShadowAdjust,
        {
            "enabled": ("bool",),
            "opacity": ("num", 0.0, 1.0),
            "blur_px": ("num", 0.0, 100.0),
            "offset_y_px": ("num", -50.0, 50.0),
        },
    ),
    "cast_shadow": (
        CastShadowAdjust,
        {
            "enabled": ("bool",),
            "angle_deg": ("num", -180.0, 180.0),
            "length_ratio": ("num", 0.0, 2.0),
            "opacity": ("num", 0.0, 1.0),
            "blur_px": ("num", 0.0, 100.0),
        },
    ),
    "reflection": (
        ReflectionAdjust,
        {
            "enabled": ("bool",),
            "opacity": ("num", 0.0, 1.0),
            "length_ratio": ("num", 0.0, 1.0),
            "blur_px": ("num", 0.0, 50.0),
            "fade": ("num", 0.0, 1.0),
            "squash": ("num", 0.2, 1.0),
            "surface_rect": ("rect",),
        },
    ),
    "rim_light": (
        RimLightAdjust,
        {
            "enabled": ("bool",),
            "strength": ("num", 0.0, 1.0),
            "angle_deg": ("num", -180.0, 180.0),
            "width_px": ("num", 1.0, 60.0),
            "color": ("color",),
        },
    ),
    "background_grade": (
        BackgroundGrade,
        {
            "exposure_ev": ("num", -0.3, 0.3),
            "contrast": ("num", -0.3, 0.3),
            "saturation": ("num", -0.3, 0.3),
            "temperature": ("num", -30.0, 30.0),
        },
    ),
}

_SCALE_REF_SPECS = {
    "head_y": ("num", 0.0, 1.0),
    "feet_y": ("num", 0.0, 1.0),
    "relative_height": ("num", 0.5, 1.5),
}

_SCENE_FIELDS = {"surface", "horizon_y", "occlusion_clear", "scale_reference"}
_TOP_LEVEL_FIELDS = set(SECTION_SPECS) | {"version", "scene", "notes"}

_COLOR_FIELD_NAMES = {
    AmbientAdjust: ("color", "shadows_color"),
    AtmosphereAdjust: ("color",),
    RimLightAdjust: ("color",),
}


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _expect_section_dict(section: str, value: object) -> dict:
    if not isinstance(value, dict):
        raise PlanError(f"{section} 类型错误: 必须是对象")
    return value


def _parse_number(path: str, value: object, lo: float, hi: float, warnings: list[str]) -> float:
    if not _is_number(value):
        raise PlanError(f"{path} 类型错误: 必须是数字")
    number = float(value)
    if not math.isfinite(number):
        raise PlanError(f"{path} 类型错误: 必须是有限数字")
    if number < lo:
        warnings.append(f"参数 {path} 超出范围 [{lo}, {hi}]，已限制为 {lo}")
        return float(lo)
    if number > hi:
        warnings.append(f"参数 {path} 超出范围 [{lo}, {hi}]，已限制为 {hi}")
        return float(hi)
    return number


def _parse_color(path: str, value: object) -> tuple[float, float, float] | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise PlanError(f"{path} 颜色格式错误: 必须是 #RRGGBB 字符串或 null")
    try:
        return parse_hex_color(value)
    except UserError as exc:
        raise PlanError(f"{path} 颜色格式错误: {exc}") from exc


def _parse_rect(path: str, value: object) -> tuple[float, float, float, float] | None:
    if value is None:
        return None
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise PlanError(f"{path} 类型错误: 必须是长度为 4 的数字序列")
    numbers: list[float] = []
    for index, item in enumerate(value):
        if not _is_number(item) or not math.isfinite(float(item)):
            raise PlanError(f"{path}[{index}] 类型错误: 必须是数字")
        numbers.append(float(item))
    x0, y0, x1, y1 = numbers
    if not (0.0 <= x0 < x1 <= 1.0 and 0.0 <= y0 < y1 <= 1.0):
        raise PlanError(
            f"{path} 参数错误: 需满足 0<=x0<x1<=1 且 0<=y0<y1<=1"
        )
    return (x0, y0, x1, y1)


def _parse_section(
    section: str,
    cls: type,
    specs: dict[str, tuple],
    raw: dict,
    warnings: list[str],
) -> object:
    for key in raw:
        if key not in specs:
            raise PlanError(f"未知字段: {section}.{key}")
    kwargs: dict[str, object] = {}
    for name, spec in specs.items():
        if name not in raw:
            continue
        value = raw[name]
        path = f"{section}.{name}"
        kind = spec[0]
        if kind == "num":
            kwargs[name] = _parse_number(path, value, spec[1], spec[2], warnings)
        elif kind == "bool":
            if not isinstance(value, bool):
                raise PlanError(f"{path} 类型错误: 必须是布尔")
            kwargs[name] = value
        elif kind == "color":
            kwargs[name] = _parse_color(path, value)
        elif kind == "rect":
            kwargs[name] = _parse_rect(path, value)
        else:  # pragma: no cover - 规格表自检
            raise PlanError(f"{path} 类型错误: 未知字段类型 {kind}")
    return cls(**kwargs)


def _parse_scene(value: object, warnings: list[str]) -> SceneGuide | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise PlanError("scene 类型错误: 必须是对象或 null")
    for key in value:
        if key not in _SCENE_FIELDS:
            raise PlanError(f"未知字段: scene.{key}")

    if "surface" not in value:
        raise PlanError("scene.surface 缺失: 必须是 ground/wall/none 之一")
    surface = value["surface"]
    if not isinstance(surface, str):
        raise PlanError("scene.surface 类型错误: 必须是字符串 ground/wall/none")
    if surface not in ("ground", "wall", "none"):
        raise PlanError(f"scene.surface 无效: {surface!r}，必须是 ground/wall/none")

    horizon_raw = value.get("horizon_y")
    if horizon_raw is None:
        horizon_y = None
    else:
        horizon_y = _parse_number("scene.horizon_y", horizon_raw, 0.0, 1.0, warnings)

    occlusion = value.get("occlusion_clear", False)
    if not isinstance(occlusion, bool):
        raise PlanError("scene.occlusion_clear 类型错误: 必须是布尔")

    scale_ref_raw = value.get("scale_reference")
    scale_ref: ScaleReference | None = None
    if scale_ref_raw is not None:
        if not isinstance(scale_ref_raw, dict):
            raise PlanError("scene.scale_reference 类型错误: 必须是对象或 null")
        for key in scale_ref_raw:
            if key not in _SCALE_REF_SPECS:
                raise PlanError(f"未知字段: scene.scale_reference.{key}")
        ref_kwargs: dict[str, float] = {}
        for name, spec in _SCALE_REF_SPECS.items():
            if name not in scale_ref_raw:
                if name == "relative_height":
                    continue
                raise PlanError(f"scene.scale_reference.{name} 缺失: 必填")
            ref_kwargs[name] = _parse_number(
                f"scene.scale_reference.{name}",
                scale_ref_raw[name],
                spec[1],
                spec[2],
                warnings,
            )
        head_y = ref_kwargs["head_y"]
        feet_y = ref_kwargs["feet_y"]
        if feet_y <= head_y:
            raise PlanError("scene.scale_reference 需满足 feet_y > head_y")
        scale_ref = ScaleReference(**ref_kwargs)

    return SceneGuide(
        surface=surface,
        horizon_y=horizon_y,
        occlusion_clear=occlusion,
        scale_reference=scale_ref,
    )


def parse_plan(data: object) -> tuple[ComposePlan, list[str]]:
    if not isinstance(data, dict):
        raise PlanError("方案根节点类型错误: 必须是对象")
    for key in data:
        if key not in _TOP_LEVEL_FIELDS:
            raise PlanError(f"未知字段: {key}")

    warnings: list[str] = []

    if "version" in data:
        version = data["version"]
        if not _is_number(version) or isinstance(version, float) and not version.is_integer():
            raise PlanError("version 类型错误: 必须是数字 1")
        if int(version) != 1:
            raise PlanError(f"不支持的方案版本: {version}（仅支持版本 1）")

    kwargs: dict[str, object] = {}
    for section, (cls, specs) in SECTION_SPECS.items():
        if section not in data:
            continue
        raw = _expect_section_dict(section, data[section])
        kwargs[section] = _parse_section(section, cls, specs, raw, warnings)

    if "scene" in data:
        kwargs["scene"] = _parse_scene(data["scene"], warnings)

    if "notes" in data:
        notes = data["notes"]
        if not isinstance(notes, str):
            raise PlanError("notes 类型错误: 必须是字符串")
        kwargs["notes"] = notes

    return ComposePlan(**kwargs), warnings


def _section_to_dict(obj: object) -> dict:
    result: dict[str, object] = {}
    color_fields = _COLOR_FIELD_NAMES.get(type(obj), ())
    for f in dataclasses.fields(obj):  # type: ignore[arg-type]
        value = getattr(obj, f.name)
        if f.name in color_fields:
            value = None if value is None else rgb_to_hex(value)
        elif isinstance(value, tuple):
            value = list(value)
        result[f.name] = value
    return result


def _scene_to_dict(scene: SceneGuide | None) -> dict | None:
    if scene is None:
        return None
    ref = scene.scale_reference
    return {
        "surface": scene.surface,
        "horizon_y": scene.horizon_y,
        "occlusion_clear": scene.occlusion_clear,
        "scale_reference": None
        if ref is None
        else {
            "head_y": ref.head_y,
            "feet_y": ref.feet_y,
            "relative_height": ref.relative_height,
        },
    }


def plan_to_dict(plan: ComposePlan) -> dict:
    dump: dict[str, object] = {"version": 1}
    for section in SECTION_SPECS:
        dump[section] = _section_to_dict(getattr(plan, section))
    dump["scene"] = _scene_to_dict(plan.scene)
    dump["notes"] = plan.notes
    return dump


def load_plan(path: Path) -> tuple[ComposePlan, list[str]]:
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise PlanError(f"方案 JSON 解析失败: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise PlanError(f"方案 JSON 解析失败: {exc}") from exc
    if not isinstance(data, dict):
        raise PlanError("方案 JSON 根节点必须是对象")
    return parse_plan(data)
