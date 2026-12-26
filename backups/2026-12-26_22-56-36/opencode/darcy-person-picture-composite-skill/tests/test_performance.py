import time
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from scripts.compose import compose_images
from scripts.inspect_images import analyze
from scripts.params import parse_plan
from tests.helpers import person_rgba

pytestmark = pytest.mark.integration


def _background(width: int, height: int) -> np.ndarray:
    xx = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]
    yy = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    bg = np.empty((height, width, 3), dtype=np.float32)
    bg[..., 0] = 0.20 + 0.55 * xx
    bg[..., 1] = 0.30 + 0.35 * yy
    bg[..., 2] = 0.55 - 0.25 * xx
    return np.clip(bg, 0.0, 1.0)


def _save_rgb(arr: np.ndarray, path: Path) -> None:
    Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(path)


def _save_rgba(arr: np.ndarray, path: Path) -> None:
    Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8), "RGBA").save(path)


def _full_plan():
    data = {
        "scene": {"surface": "ground", "horizon_y": 0.35, "occlusion_clear": True},
        "placement": {"center_x": 0.55, "bottom_y": 0.90, "height_ratio": 0.62},
        "background_grade": {"exposure_ev": 0.05, "contrast": 0.05, "saturation": 0.05, "temperature": 5.0},
        "portrait_adjust": {
            "exposure_ev": 0.1, "contrast": 0.1, "highlights": 0.1, "shadows": 0.1,
            "clarity": 0.2, "temperature": 5.0, "saturation": 0.1, "sharpness": 0.2,
            "grain_strength": 0.2, "grain_size_px": 1.5, "dof_blur_px": 4.0,
        },
        "skin": {"temperature": 5.0, "saturation": 0.05},
        "ambient": {"strength": 0.1, "shadows_strength": 0.1},
        "relight": {"enabled": True, "angle_deg": 45.0, "strength": 0.3},
        "light_wrap": {"enabled": True, "strength": 0.2, "width_px": 16.0},
        "atmosphere": {"strength": 0.1, "gradient": 0.2},
        "edge": {"feather_px": 1.0, "choke_px": 0.5, "decontaminate": 0.5, "matte_cleanup": 0.3},
        "contact_shadow": {"enabled": True},
        "cast_shadow": {"enabled": True, "angle_deg": 45.0},
        "reflection": {"enabled": True, "opacity": 0.2, "length_ratio": 0.3},
        "rim_light": {"enabled": True, "angle_deg": 45.0, "strength": 0.2},
    }
    plan, warnings = parse_plan(data)
    assert warnings == []
    return plan


def _compose_case(tmp_path: Path, width: int, height: int, budget: float) -> None:
    case = tmp_path / f"case_{width}x{height}"
    case.mkdir()
    portrait_path = case / "人像 A.png"
    bg_path = case / "场景 B.png"
    _save_rgba(person_rgba(600, 1100, margin=50), portrait_path)
    _save_rgb(_background(width, height), bg_path)
    plan = _full_plan()
    start = time.perf_counter()
    result = compose_images(portrait_path, bg_path, plan, output_path=case / "合成结果.png")
    elapsed = time.perf_counter() - start
    output = Path(result["output"])
    assert output.exists() and result["size"] == (width, height)
    print(f"[性能] {width}x{height} 完整合成（含读图、全阶段、PNG 写出）: {elapsed:.2f}s / 预算 {budget:.0f}s")
    assert elapsed <= budget, (
        f"{width}x{height} 完整合成耗时 {elapsed:.2f}s 超过预算 {budget:.0f}s；"
        "请先定位热点优化（禁止提高预算或缩小图片）后重跑"
    )


def test_compose_2000x1500_within_10s(tmp_path: Path) -> None:
    _compose_case(tmp_path, 2000, 1500, 10.0)


def test_compose_4000x3000_within_25s(tmp_path: Path) -> None:
    _compose_case(tmp_path, 4000, 3000, 25.0)


def test_inspect_12mp_within_5s(tmp_path: Path) -> None:
    portrait_path = tmp_path / "人像 A.png"
    bg_path = tmp_path / "场景 B.png"
    _save_rgba(person_rgba(600, 1100, margin=50), portrait_path)
    _save_rgb(_background(4000, 3000), bg_path)
    start = time.perf_counter()
    result = analyze(portrait_path, bg_path, roi=(0.3, 0.3, 0.8, 0.9))
    elapsed = time.perf_counter() - start
    assert result["background"]["roi"] == [0.3, 0.3, 0.8, 0.9]
    assert result["background"]["roi_stats"] is not None
    print(f"[性能] 12MP inspect_images.analyze（含读图与 ROI）: {elapsed:.2f}s / 预算 5s")
    assert elapsed <= 5.0, f"12MP inspect 耗时 {elapsed:.2f}s 超过预算 5s；请先优化后重跑"
