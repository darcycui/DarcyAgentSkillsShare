import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

import scripts.quality as quality_module
from scripts.inspect_images import analyze, format_summary, main, parse_roi_text
from scripts.core import UserError
from tests.helpers import person_rgba, solid_rgb


def _save_rgba(arr: np.ndarray, path: Path) -> None:
    data = np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(data, "RGBA").save(path)


def _save_rgb(arr: np.ndarray, path: Path) -> None:
    data = np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(data, "RGB").save(path)


@pytest.fixture()
def sample_paths(tmp_path: Path):
    portrait = tmp_path / "人像 A.png"
    background = tmp_path / "场景 图.png"
    _save_rgba(person_rgba(32, 64, rgb=(0.80, 0.55, 0.42), margin=4), portrait)
    _save_rgb(solid_rgb(60, 60, (0.08, 0.10, 0.22)), background)
    return portrait, background


def test_analyze_structure_directions_and_no_angle_keys(sample_paths) -> None:
    portrait, background = sample_paths
    result = analyze(portrait, background)
    assert set(result) == {"portrait", "background", "suggestions"}
    assert result["portrait"]["bbox"] == [4, 4, 36, 68]
    assert result["portrait"]["foreground_ratio"] == pytest.approx((32 * 64) / (40 * 72), rel=1e-3)
    assert set(result["portrait"]["color_context"]) == {"highlight_color", "shadow_color", "dominant_color"}
    assert result["background"]["roi_stats"] is None and result["background"]["roi"] is None
    sug = result["suggestions"]
    assert sug["exposure_ev"] < 0.0
    assert sug["temperature"] < 0.0
    assert -1.5 <= sug["exposure_ev"] <= 1.5 and -60.0 <= sug["temperature"] <= 60.0
    assert all("angle" not in key and "shadow_enabled" not in key for key in sug)
    for key in ("ambient_color", "ambient_shadows_color", "light_wrap_color", "atmosphere_color"):
        assert isinstance(sug[key], str) and sug[key].startswith("#") and len(sug[key]) == 7
    json.dumps(result, ensure_ascii=False)


def test_temperature_suggestion_uses_calibrated_coefficient(sample_paths) -> None:
    portrait, background = sample_paths
    result = analyze(portrait, background)
    d_b = (
        result["portrait"]["stats"]["warmth_b"]
        - result["background"]["roi_stats" if result["background"]["roi_stats"] is not None else "stats"]["warmth_b"]
    )
    expected = min(60.0, max(-60.0, -3.0 * d_b))
    assert result["suggestions"]["temperature"] == pytest.approx(expected, abs=1e-6)


def test_analyze_roi_uses_roi_stats_and_does_not_modify_files(tmp_path: Path) -> None:
    portrait = tmp_path / "a.png"
    bg_path = tmp_path / "b.png"
    _save_rgba(person_rgba(20, 40, rgb=(0.8, 0.55, 0.42), margin=2), portrait)
    bg = solid_rgb(40, 40, (0.9, 0.9, 0.9))
    bg[:, 20:] = (0.05, 0.05, 0.05)
    _save_rgb(bg, bg_path)
    before = (portrait.read_bytes(), bg_path.read_bytes())
    full = analyze(portrait, bg_path)
    roi = analyze(portrait, bg_path, roi=(0.0, 0.0, 0.5, 1.0))
    assert roi["background"]["roi"] == [0.0, 0.0, 0.5, 1.0]
    assert roi["background"]["roi_stats"]["luminance_l"] > full["background"]["stats"]["luminance_l"]
    assert full["background"]["roi_stats"] is None
    assert (portrait.read_bytes(), bg_path.read_bytes()) == before


def test_analyze_reuses_quality_compute_stats(monkeypatch, sample_paths) -> None:
    calls = []
    original = quality_module.compute_stats

    def wrapped(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(quality_module, "compute_stats", wrapped)
    portrait, background = sample_paths
    analyze(portrait, background, roi=(0.0, 0.0, 1.0, 1.0))
    assert len(calls) >= 3


def test_main_json_and_text_outputs(sample_paths, capsys) -> None:
    portrait, background = sample_paths
    rc = main([str(portrait), str(background), "--json"])
    assert rc == 0
    out = capsys.readouterr().out
    parsed = json.loads(out)
    assert set(parsed) == {"portrait", "background", "suggestions"}
    rc2 = main([str(portrait), str(background)])
    assert rc2 == 0
    text = capsys.readouterr().out
    assert "人像" in text and "背景" in text and "调参建议" in text and "仅供参考" in text
    assert format_summary(parsed) == format_summary(parsed)


def test_main_rejects_bad_portrait_and_missing_file(sample_paths, tmp_path: Path, capsys) -> None:
    _, background = sample_paths
    opaque = tmp_path / "不透明.png"
    Image.new("RGB", (10, 10), "white").save(opaque)
    rc = main([str(opaque), str(background)])
    assert rc == 1
    out = capsys.readouterr().out
    assert "错误:" in out and "透明背景" in out
    rc2 = main([str(tmp_path / "不存在.png"), str(background)])
    assert rc2 == 1
    out2 = capsys.readouterr().out
    assert "错误:" in out2 and "无法读取" in out2


def test_parse_roi_text_and_invalid_roi(sample_paths, capsys) -> None:
    assert parse_roi_text("0, 0.25, 0.5, 1") == pytest.approx((0.0, 0.25, 0.5, 1.0))
    with pytest.raises(UserError, match="ROI"):
        parse_roi_text("0.5,0,0.4,1")
    with pytest.raises(UserError, match="ROI"):
        parse_roi_text("1,2,3")
    with pytest.raises(UserError, match="ROI"):
        parse_roi_text("a,b,c,d")
    portrait, background = sample_paths
    assert main([str(portrait), str(background), "--roi", "0.6,0,0.4,1"]) == 1
    out = capsys.readouterr().out
    assert "错误:" in out and "ROI" in out


def test_analyze_raises_user_error_for_missing_background(sample_paths, tmp_path: Path) -> None:
    portrait, _ = sample_paths
    with pytest.raises(UserError, match="无法读取"):
        analyze(portrait, tmp_path / "missing.jpg")
