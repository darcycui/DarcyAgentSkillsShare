import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from tests.helpers import person_rgba, solid_rgb

ROOT = Path(__file__).resolve().parent.parent
SCENE = {"surface": "ground", "horizon_y": 0.3, "occlusion_clear": True}


def _save(arr: np.ndarray, path: Path, mode: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8), mode).save(path)


def _env():
    return {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}


def _run(args, cwd: Path):
    return subprocess.run(
        [sys.executable, *args], cwd=str(cwd), capture_output=True, text=True,
        encoding="utf-8", env=_env(),
    )


def _assets(base: Path):
    portrait = base / "素材" / "人像 A.png"
    bg = base / "素材" / "场景 图.png"
    _save(person_rgba(16, 24, margin=4), portrait, "RGBA")
    _save(solid_rgb(60, 60, (0.20, 0.35, 0.50)), bg, "RGB")
    plan = base / "配置 目录" / "方案.json"
    plan.parent.mkdir(parents=True, exist_ok=True)
    plan.write_text(json.dumps({"scene": SCENE}, ensure_ascii=False), encoding="utf-8")
    return portrait, bg, plan


@pytest.mark.integration
def test_compose_cli_subprocess_with_chinese_paths_and_report(tmp_path: Path) -> None:
    portrait, bg, plan = _assets(tmp_path)
    report = tmp_path / "输出 目录" / "质检 报告.json"
    out = tmp_path / "输出 目录" / "成品 结果.png"
    before = (portrait.read_bytes(), bg.read_bytes())
    proc = _run([
        str(ROOT / "scripts" / "compose.py"),
        "--portrait", str(portrait), "--background", str(bg), "--plan", str(plan),
        "--output", str(out), "--report", str(report),
    ], cwd=tmp_path)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert f"已保存: {out.resolve()}" in proc.stdout
    assert out.exists() and report.exists()
    assert (portrait.read_bytes(), bg.read_bytes()) == before
    payload = json.loads(report.read_text(encoding="utf-8"))
    assert set(payload) == {"output", "applied", "match_metrics", "input_sha256", "warnings"}
    with Image.open(out) as im:
        assert im.mode == "RGB" and im.size == (60, 60)


@pytest.mark.integration
def test_compose_cli_subprocess_missing_plan_and_gate(tmp_path: Path) -> None:
    portrait, bg, plan = _assets(tmp_path)
    out = tmp_path / "不应产生.png"
    proc = _run([
        str(ROOT / "scripts" / "compose.py"),
        "--portrait", str(portrait), "--background", str(bg), "--output", str(out),
    ], cwd=tmp_path)
    assert proc.returncode == 1
    assert "错误:" in proc.stdout and "--plan" in proc.stdout
    assert not out.exists()

    gate = tmp_path / "门禁.json"
    gate.write_text(json.dumps({"scene": {"surface": "ground", "occlusion_clear": True}}), encoding="utf-8")
    proc2 = _run([
        str(ROOT / "scripts" / "compose.py"),
        "--portrait", str(portrait), "--background", str(bg), "--plan", str(gate),
        "--output", str(out),
    ], cwd=tmp_path)
    assert proc2.returncode == 1
    assert "错误:" in proc2.stdout and "场景不兼容" in proc2.stdout
    assert not out.exists()


@pytest.mark.integration
def test_inspect_cli_subprocess_json(tmp_path: Path) -> None:
    portrait, bg, _ = _assets(tmp_path)
    proc = _run([str(ROOT / "scripts" / "inspect_images.py"), str(portrait), str(bg), "--json"], cwd=tmp_path)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    payload = json.loads(proc.stdout)
    assert set(payload) == {"portrait", "background", "suggestions"}
    assert payload["portrait"]["bbox"] == [4, 4, 20, 28]
