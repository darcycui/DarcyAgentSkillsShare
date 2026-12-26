import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from scripts.compose import compose_images, main
from scripts.core import UserError, sha256_file
from scripts.params import parse_plan
from tests.helpers import person_rgba, solid_rgb


SCENE = {"surface": "ground", "horizon_y": 0.3, "occlusion_clear": True}
PERSON = (0.80, 0.55, 0.45)


def _save_rgba(arr: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8), "RGBA").save(path)


def _save_rgb(arr: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(path)


def _inputs(base: Path):
    base.mkdir(parents=True, exist_ok=True)
    portrait = base / "人像 A.png"
    bg = base / "场景 图.png"
    _save_rgba(person_rgba(16, 24, rgb=PERSON, margin=4), portrait)
    _save_rgb(solid_rgb(60, 60, (0.20, 0.35, 0.50)), bg)
    return portrait, bg


def _plan(**sections):
    data = {"scene": dict(SCENE)}
    data.update(sections)
    plan, warnings = parse_plan(data)
    assert warnings == []
    return plan


def test_compose_images_success_report_and_output_file(tmp_path: Path, monkeypatch) -> None:
    portrait, bg = _inputs(tmp_path / "输入 目录")
    report_path = tmp_path / "报告 输出" / "报告.json"
    out_dir = tmp_path / "新目录" / "Output" / "合成"
    monkeypatch.setattr("scripts.compose.default_output_dir", lambda: out_dir)
    sha_a, sha_b = sha256_file(portrait), sha256_file(bg)

    result = compose_images(portrait, bg, _plan(), report_path=report_path)

    expected = (out_dir / "人像 A__场景 图_合成.png").resolve()
    assert result["output"] == str(expected)
    assert expected.exists() and result["size"] == (60, 60)
    assert not list(bg.parent.glob("*_合成*.png"))
    assert sha256_file(portrait) == sha_a and sha256_file(bg) == sha_b
    with Image.open(expected) as im:
        assert im.mode == "RGB" and im.size == (60, 60)
    assert report_path.exists()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert set(report) == {"output", "applied", "match_metrics", "input_sha256", "warnings"}
    assert report["output"] == str(expected)
    assert report["applied"]["version"] == 1
    scene = report["applied"]["scene"]
    assert scene["surface"] == "ground"
    assert scene["horizon_y"] == pytest.approx(0.3) and scene["occlusion_clear"] is True
    assert report["applied"]["skin"]["protect"] == 0.35
    assert report["input_sha256"] == {"portrait": sha_a, "background": sha_b}
    metrics = report["match_metrics"]
    assert set(metrics) >= {
        "before", "after", "halo_index", "fringe_chroma_index", "skin_shift_delta_e", "thresholds", "warnings",
    }
    assert set(metrics["after"]) >= {"delta_l", "delta_std", "delta_chroma", "delta_b", "sharpness_ratio", "noise_ratio"}
    assert isinstance(report["warnings"], list) and isinstance(result["warnings"], list)


def test_compose_images_sequence_force_and_input_protection(tmp_path: Path, monkeypatch) -> None:
    out_dir = tmp_path / "默认 输出" / "合成"
    monkeypatch.setattr("scripts.compose.default_output_dir", lambda: out_dir)
    portrait, bg = _inputs(tmp_path / "重复 命名")
    first = compose_images(portrait, bg, _plan())
    second = compose_images(portrait, bg, _plan())
    assert Path(first["output"]).name == "人像 A__场景 图_合成.png"
    assert Path(second["output"]).name == "人像 A__场景 图_合成_2.png"
    assert Path(first["output"]).parent == out_dir.resolve()
    assert Path(second["output"]).parent == out_dir.resolve()
    assert Path(first["output"]).exists() and Path(second["output"]).exists()
    assert not list(bg.parent.glob("*_合成*.png"))

    target = tmp_path / "指定 输出.png"
    target.write_bytes(b"old-content")
    with pytest.raises(UserError, match="已存在"):
        compose_images(portrait, bg, _plan(), output_path=target)
    assert target.read_bytes() == b"old-content"

    forced = compose_images(portrait, bg, _plan(), output_path=target, force=True)
    assert forced["output"] == str(target.resolve())
    assert target.read_bytes() != b"old-content"

    portrait_bytes, bg_bytes = portrait.read_bytes(), bg.read_bytes()
    with pytest.raises(UserError, match="输入"):
        compose_images(portrait, bg, _plan(), output_path=portrait, force=True)
    with pytest.raises(UserError, match="输入"):
        compose_images(portrait, bg, _plan(), output_path=bg, force=True)
    assert portrait.read_bytes() == portrait_bytes and bg.read_bytes() == bg_bytes


def test_compose_images_scene_gate_rejects_before_any_output(tmp_path: Path, monkeypatch) -> None:
    case = tmp_path / "门禁 场景"
    portrait, bg = _inputs(case)
    out_dir = tmp_path / "不应创建"
    default_out = tmp_path / "默认 不应创建"
    monkeypatch.setattr("scripts.compose.default_output_dir", lambda: default_out)
    report = out_dir / "报告.json"
    original = {p.name for p in case.iterdir()}

    no_scene, _ = parse_plan({"placement": {"center_x": 0.5}})
    with pytest.raises(UserError, match="场景不兼容，已拒绝合成") as exc1:
        compose_images(portrait, bg, no_scene, output_path=out_dir / "输出.png", report_path=report)
    assert "scene" in str(exc1.value)

    no_horizon, _ = parse_plan({"scene": {"surface": "ground", "occlusion_clear": True}})
    with pytest.raises(UserError, match="场景不兼容，已拒绝合成") as exc2:
        compose_images(portrait, bg, no_horizon, output_path=out_dir / "输出.png", report_path=report)
    assert "horizon_y" in str(exc2.value)

    with pytest.raises(UserError, match="场景不兼容，已拒绝合成"):
        compose_images(portrait, bg, no_scene)
    assert not out_dir.exists() and not default_out.exists()
    assert {p.name for p in case.iterdir()} == original


def test_compose_images_invalid_inputs_raise_user_error_no_output(tmp_path: Path, monkeypatch) -> None:
    case = tmp_path / "输入 校验"
    portrait, bg = _inputs(case)
    plan = _plan()
    default_out = tmp_path / "不应创建"
    monkeypatch.setattr("scripts.compose.default_output_dir", lambda: default_out)

    with pytest.raises(UserError, match="无法读取"):
        compose_images(portrait, case / "不存在.jpg", plan)
    opaque = case / "不透明.png"
    Image.new("RGB", (16, 16), "white").save(opaque)
    with pytest.raises(UserError, match="透明背景"):
        compose_images(opaque, bg, plan)
    broken = case / "坏图.png"
    broken.write_bytes(b"not an image")
    with pytest.raises(UserError, match="无法读取"):
        compose_images(portrait, broken, plan)
    assert not default_out.exists()
    assert {p.name for p in case.iterdir()} == {"人像 A.png", "场景 图.png", "不透明.png", "坏图.png"}


def test_main_success_report_and_warnings(tmp_path: Path, capsys, monkeypatch) -> None:
    portrait, bg = _inputs(tmp_path / "命令 行")
    out_dir = tmp_path / "合成 输出"
    monkeypatch.setattr("scripts.compose.default_output_dir", lambda: out_dir)
    plan_path = tmp_path / "方案.json"
    plan_path.write_text(
        json.dumps({"scene": SCENE, "portrait_adjust": {"exposure_ev": 9.0}}, ensure_ascii=False),
        encoding="utf-8",
    )
    report_path = tmp_path / "报告.json"
    rc = main([
        "--portrait", str(portrait), "--background", str(bg), "--plan", str(plan_path),
        "--report", str(report_path),
    ])
    out = capsys.readouterr().out
    assert rc == 0
    expected = (out_dir / "人像 A__场景 图_合成.png").resolve()
    assert f"已保存: {expected}" in out
    assert "尺寸: 60×60" in out
    assert "警告:" in out and "exposure_ev" in out
    assert report_path.exists()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["output"] == str(expected)
    assert report["applied"]["portrait_adjust"]["exposure_ev"] == 2.0
    assert isinstance(report["warnings"], list)
    warning_lines = [line for line in out.splitlines() if line.startswith("警告:")]
    assert any("exposure_ev" in line for line in warning_lines)
    assert any(line.startswith("已保存: ") for line in out.splitlines())


def test_main_default_output_uses_default_dir(tmp_path: Path, capsys, monkeypatch) -> None:
    portrait, bg = _inputs(tmp_path / "默认 输出")
    out_dir = tmp_path / "新 输出" / "合成"
    monkeypatch.setattr("scripts.compose.default_output_dir", lambda: out_dir)
    plan_path = tmp_path / "方案.json"
    plan_path.write_text(json.dumps({"scene": SCENE}, ensure_ascii=False), encoding="utf-8")

    rc = main(["--portrait", str(portrait), "--background", str(bg), "--plan", str(plan_path)])
    out = capsys.readouterr().out
    expected = (out_dir / "人像 A__场景 图_合成.png").resolve()
    assert rc == 0
    assert f"已保存: {expected}" in out
    assert expected.exists()
    assert not list(bg.parent.glob("*_合成*.png"))


def test_main_explicit_output_overrides_default_dir(tmp_path: Path, capsys, monkeypatch) -> None:
    portrait, bg = _inputs(tmp_path / "显式 输出")
    default_out = tmp_path / "默认 不应写入"
    monkeypatch.setattr("scripts.compose.default_output_dir", lambda: default_out)
    plan_path = tmp_path / "方案.json"
    plan_path.write_text(json.dumps({"scene": SCENE}, ensure_ascii=False), encoding="utf-8")
    explicit = tmp_path / "指定目录" / "成品.png"

    rc = main([
        "--portrait", str(portrait), "--background", str(bg), "--plan", str(plan_path),
        "--output", str(explicit),
    ])
    out = capsys.readouterr().out
    assert rc == 0
    assert f"已保存: {explicit.resolve()}" in out
    assert explicit.exists()
    assert not default_out.exists()


def test_main_missing_plan_and_business_errors_return_one(tmp_path: Path, capsys, monkeypatch) -> None:
    portrait, bg = _inputs(tmp_path / "错误 场景")
    default_out = tmp_path / "不应创建"
    monkeypatch.setattr("scripts.compose.default_output_dir", lambda: default_out)

    rc = main(["--portrait", str(portrait), "--background", str(bg)])
    out = capsys.readouterr().out
    assert rc == 1 and "错误:" in out and "--plan" in out

    rc = main(["--portrait", str(portrait), "--background", str(bg), "--plan", str(tmp_path / "无 方案.json")])
    out = capsys.readouterr().out
    assert rc == 1 and "错误:" in out

    bad_roi = tmp_path / "坏ROI.json"
    bad_roi.write_text(json.dumps({"scene": SCENE}), encoding="utf-8")
    rc = main([
        "--portrait", str(portrait), "--background", str(bg), "--plan", str(bad_roi),
        "--roi", "1,2,3",
    ])
    out = capsys.readouterr().out
    assert rc == 1 and "错误:" in out and "ROI" in out
    assert not default_out.exists()

    gate_plan = tmp_path / "门禁.json"
    gate_plan.write_text(json.dumps({"scene": {"surface": "ground", "occlusion_clear": True}}), encoding="utf-8")
    rc = main(["--portrait", str(portrait), "--background", str(bg), "--plan", str(gate_plan)])
    out = capsys.readouterr().out
    assert rc == 1 and "错误:" in out and "场景不兼容" in out
    assert not default_out.exists()

    broken_json = tmp_path / "坏.json"
    broken_json.write_text("{not json", encoding="utf-8")
    rc = main(["--portrait", str(portrait), "--background", str(bg), "--plan", str(broken_json)])
    out = capsys.readouterr().out
    assert rc == 1 and "错误:" in out and "JSON" in out
    assert not default_out.exists()
