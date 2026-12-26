import numpy as np
import pytest

from scripts import compose as compose_module
from scripts.core import (
    Layer, ShadowField, ShadowLayers, clip_rgb_hue_preserved, linear_to_srgb, srgb_to_linear,
)
from scripts.params import ComposePlan, SceneGuide, SkinAdjust
from scripts.stages.ambient import apply_ambient
from scripts.stages.background import apply_background_grade
from scripts.stages.color import apply_color
from scripts.stages.edges import apply_edges
from scripts.stages.lighting_edges import apply_lighting_edges
from scripts.stages.placement import place_portrait
from scripts.stages.relight import apply_relight
from scripts.stages.shadows import build_shadow_layers
from scripts.stages.skin import apply_skin
from scripts.stages.atmosphere import apply_atmosphere
from scripts.stages.texture import apply_texture
from scripts.stages.tone import apply_tone
from scripts.compose import compose_layers, compose_pixels
from tests.helpers import person_rgba


def _plan(**overrides) -> ComposePlan:
    base = dict(scene=SceneGuide(surface="ground", horizon_y=0.2, occlusion_clear=True))
    base.update(overrides)
    return ComposePlan(**base)


def _sample():
    portrait = person_rgba(16, 24, rgb=(0.8, 0.55, 0.45), margin=4)
    bg = np.zeros((80, 80, 3), dtype=np.float32)
    bg[:] = (0.10, 0.30, 0.50)
    return portrait, bg


def _wrap(name, fn, events, calls=None):
    def wrapper(*args, **kwargs):
        events.append(name)
        if calls is not None:
            calls[name] = (args, kwargs)
        return fn(*args, **kwargs)
    return wrapper


def test_compose_layers_attenuation_reflection_portrait_in_linear_light() -> None:
    bg = np.full((10, 12, 3), 0.5, dtype=np.float32)
    atten = np.full((6, 8), 0.5, dtype=np.float32)
    field = ShadowField(atten=atten, x=-1, y=-1)
    ref_rgba = np.zeros((4, 6, 4), dtype=np.float32)
    ref_rgba[..., :3] = (0.9, 0.2, 0.1)
    ref_rgba[..., 3] = 0.5
    ref = Layer(rgba=ref_rgba, x=0, y=0)
    port_rgba = np.zeros((6, 4, 4), dtype=np.float32)
    port_rgba[..., :3] = (0.2, 0.6, 0.3)
    port_rgba[..., 3] = 1.0
    port = Layer(rgba=port_rgba, x=3, y=2)
    bg_before, ref_before, port_before = bg.copy(), ref_rgba.copy(), port_rgba.copy()

    out = compose_layers(bg, port, ShadowLayers(attenuation=field, reflection=ref))

    expected = srgb_to_linear(bg)
    expected[:5, :7] *= 0.5  # field 画布范围 x=-1..6、y=-1..4，可见部分 y 0..4、x 0..6
    ref_lin = srgb_to_linear(ref_rgba[..., :3])
    expected[:4, :6] = expected[:4, :6] * 0.5 + ref_lin * 0.5
    expected[2:8, 3:7] = srgb_to_linear(port_rgba[..., :3])  # alpha=1 的人像盖在倒影与阴影之上
    expected = clip_rgb_hue_preserved(linear_to_srgb(expected))

    assert out.dtype == np.float32 and out.shape == bg.shape
    assert np.allclose(out, expected, atol=1e-5)
    # 人像覆盖处等于人像颜色（倒影/阴影不覆盖人像）
    assert np.allclose(out[2:8, 3:7], port_rgba[..., :3], atol=2e-3)
    # 倒影区域 (0..4, 0..6) 内、人像之外是 B 衰减后与倒影的混合
    r, c = 0, 0
    assert out[r, c, 0] > out[r, c, 1] > out[r, c, 2]
    assert np.array_equal(bg, bg_before) and np.array_equal(ref_rgba, ref_before)
    assert np.array_equal(port_rgba, port_before)


def test_attenuation_multiplies_linear_background_and_preserves_texture() -> None:
    bg = np.zeros((8, 8, 3), dtype=np.float32)
    bg[0::2] = (0.2, 0.2, 0.2)
    bg[1::2] = (0.8, 0.8, 0.8)
    field = ShadowField(atten=np.full((8, 8), 0.5, dtype=np.float32), x=0, y=0)
    layer = Layer(rgba=np.zeros((1, 1, 4), dtype=np.float32), x=0, y=0)
    out = compose_layers(bg, layer, ShadowLayers(attenuation=field, reflection=None))
    expected = linear_to_srgb(srgb_to_linear(bg) * 0.5)
    assert np.allclose(out, expected, atol=1e-5)
    assert out[1::2].mean() > out[0::2].mean() + 0.2
    ratio_lin = srgb_to_linear(out[1::2].mean()) / srgb_to_linear(out[0::2].mean())
    assert ratio_lin == pytest.approx(float(srgb_to_linear(np.float32(0.8)) / srgb_to_linear(np.float32(0.2))), rel=0.02)


def test_compose_pixels_runs_stages_in_fixed_order(monkeypatch) -> None:
    events: list[str] = []
    calls = {}
    patched = {
        "apply_background_grade": apply_background_grade,
        "color_context": compose_module.color_context,
        "place_portrait": place_portrait,
        "apply_tone": apply_tone,
        "apply_color": apply_color,
        "apply_skin": apply_skin,
        "apply_ambient": apply_ambient,
        "apply_relight": apply_relight,
        "apply_atmosphere": apply_atmosphere,
        "apply_edges": apply_edges,
        "apply_texture": apply_texture,
        "apply_lighting_edges": apply_lighting_edges,
        "build_shadow_layers": build_shadow_layers,
        "compose_layers": compose_layers,
        "evaluate_match": compose_module.evaluate_match,
    }
    for name, fn in patched.items():
        monkeypatch.setattr(compose_module, name, _wrap(name, fn, events, calls))
    portrait, bg = _sample()
    result = compose_pixels(portrait, bg, _plan(), seed=5)
    assert events == [
        "apply_background_grade", "color_context", "place_portrait", "apply_tone",
        "apply_color", "apply_skin", "apply_ambient", "apply_relight", "apply_atmosphere",
        "apply_edges", "apply_texture", "apply_lighting_edges", "build_shadow_layers",
        "compose_layers", "evaluate_match",
    ]
    assert set(result) == {
        "rgb", "match_metrics", "background", "placed_before", "layer", "shadows", "warnings",
    }
    # evaluate_match 收到的是：调前=仅放置后图层、调后=S11 后图层、B1、成品
    args, kwargs = calls["evaluate_match"]
    assert args[0] is result["placed_before"] and args[1] is result["layer"]
    assert args[2] is result["background"] and args[3] is result["rgb"]
    assert kwargs.get("roi") is None
    # 传给 S11/S12 的背景是 S1 之后的 B1
    assert calls["apply_lighting_edges"][0][3] is result["background"]
    assert calls["build_shadow_layers"][0][1] == (80, 80)


def test_compose_pixels_default_plan_places_portrait_on_background() -> None:
    portrait, bg = _sample()
    result = compose_pixels(portrait, bg, _plan())
    rgb = result["rgb"]
    assert rgb.shape == (80, 80, 3) and rgb.dtype == np.float32
    assert rgb.min() >= 0.0 and rgb.max() <= 1.0
    assert result["placed_before"].x == 24 and result["placed_before"].y == 26
    assert result["placed_before"].rgba.shape == (48, 32, 4)
    assert np.array_equal(result["background"], bg)
    # 人像之外保持 B 原样
    assert np.allclose(rgb[:20, :20], bg[:20, :20], atol=2e-3)
    assert np.allclose(rgb[78:, 78:], bg[78:, 78:], atol=2e-3)
    # 人像中心为人物颜色（默认参数无调整）
    assert np.allclose(rgb[50, 40], (0.8, 0.55, 0.45), atol=3e-3)
    metrics = result["match_metrics"]
    assert set(metrics) >= {"before", "after", "halo_index", "fringe_chroma_index", "skin_shift_delta_e", "warnings"}
    assert result["warnings"] == []


def test_compose_pixels_roi_context_skin_protect_and_seed(monkeypatch) -> None:
    captured = {}
    real_context = compose_module.color_context
    real_color = apply_color
    real_texture = apply_texture

    def fake_context(rgb, mask=None):
        captured["mask"] = None if mask is None else mask.copy()
        return real_context(rgb, mask=mask)

    def spy_color(layer, adjust, skin_protect=0.35):
        captured["protect"] = skin_protect
        return real_color(layer, adjust, skin_protect=skin_protect)

    def spy_texture(layer, adjust, seed=0):
        captured["seed"] = seed
        return real_texture(layer, adjust, seed=seed)

    monkeypatch.setattr(compose_module, "color_context", fake_context)
    monkeypatch.setattr(compose_module, "apply_color", spy_color)
    monkeypatch.setattr(compose_module, "apply_texture", spy_texture)
    portrait, bg = _sample()
    plan = _plan(skin=SkinAdjust(protect=0.8))
    compose_pixels(portrait, bg, plan, seed=17, roi=(0.25, 0.25, 0.75, 0.75))
    mask = captured["mask"]
    assert mask is not None and mask.dtype == bool and mask.shape == (80, 80)
    assert int(mask.sum()) == 40 * 40
    assert bool(mask[20, 20]) and bool(mask[59, 59])
    assert not bool(mask[0, 0]) and not bool(mask[60, 60]) and not bool(mask[20, 19])
    assert captured["protect"] == pytest.approx(0.8)
    assert captured["seed"] == 17
    # 无 ROI 时上下文用整图（mask=None）
    compose_pixels(portrait, bg, plan, seed=1)
    assert captured["mask"] is None
