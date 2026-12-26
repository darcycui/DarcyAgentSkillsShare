from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "SKILL.md"
SETUP = ROOT / "setup.bat"
SPEC = ROOT / "docs" / "superpowers" / "specs" / "2026-12-18-darcy-person-picture-composite-skill-design.md"
PLAN = ROOT / "docs" / "superpowers" / "plans" / "2026-12-18-darcy-person-picture-composite-skill.md"
ADJUSTMENTS = ROOT / "docs" / "superpowers" / "plans" / "2026-12-18-darcy-person-picture-composite-skill-adjustments.md"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_skill_frontmatter_workflow_and_keywords() -> None:
    text = _text(SKILL)
    assert text.startswith("---\n")
    frontmatter = text.split("---\n", 2)[1]
    assert "name: darcy-person-picture-composite-skill" in frontmatter
    assert "description:" in frontmatter
    for keyword in ("透明底", "合成", "看图"):
        assert keyword in frontmatter
    required = [
        r"<技能目录>\.venv\Scripts\python.exe",
        "setup.bat",
        "看不到图", "禁止盲合",
        "scene", "surface", "horizon_y", "occlusion_clear", "scale_reference",
        "ground", "wall", "none",
        "遮挡穿插", "不得伪造",
        "inspect_images.py", "compose.py", "--plan", "--report", "--roi", "--force",
        "inspect_images.py",
        "光源方位角", "来向",
        "一轮只改一组", "最多 3 轮", "仅供参考",
        "halo_index", "fringe_chroma_index", "skin_shift_delta_e",
        "SHA-256", "已保存: ", "警告: ", "错误: ",
        "人像抠图", r"C:\Users\DarcyCH\AppData\Local\Temp\opencode",
        r"<技能目录>\原图", r"<技能目录>\Output", "默认输入", "默认成品输出",
        "A主名去掉末尾", "__", "同名", "让用户选",
        "预览", "自然语言",
    ]
    for item in required:
        assert item in text, f"SKILL.md 缺少必需内容: {item!r}"


def test_skill_documents_all_parameters_and_angles() -> None:
    text = _text(SKILL)
    params = [
        "center_x", "bottom_y", "height_ratio", "flip_horizontal", "rotate_deg",
        "exposure_ev", "contrast", "highlights", "shadows", "whites", "blacks", "gamma", "clarity",
        "temperature", "tint", "saturation", "vibrance", "hue_shift",
        "protect", "luminance",
        "strength", "shadows_strength", "shadows_color",
        "angle_deg", "light_wrap", "rim_light", "width_px",
        "gradient", "feather_px", "choke_px", "decontaminate", "matte_cleanup",
        "sharpness", "dof_blur_px", "dof_focus_y", "dof_range",
        "grain_strength", "grain_size_px",
        "offset_y_px", "opacity", "blur_px", "length_ratio", "fade", "squash", "surface_rect",
        "background_grade",
    ]
    for param in params:
        assert param in text, f"SKILL.md 参数速查缺少: {param}"
    for marker in ("0°", "90°", "-90°", "180°", "正上方", "右侧", "左侧", "影向"):
        assert marker in text, f"SKILL.md 角度语义缺少: {marker}"


def test_skill_default_directories_replace_old_same_dir_rule() -> None:
    text = _text(SKILL)
    assert r"<B目录>\<B原名>_合成.png" not in text
    assert "默认写到 B 同目录" not in text
    assert "<父目录>" not in text
    assert r"Output\抠图" not in text
    assert r"Output\合成" not in text
    assert r"<技能目录>\原图" in text
    assert r"<技能目录>\Output" in text
    assert r"<技能目录>\Output\<A主名去掉末尾_抠图>__<B主名>_合成.png" in text
    assert r"<技能目录>\Output\P1056508__P1033776_合成.png" in text
    assert "P1056508__P1033776_合成.png" in text
    assert "Junction" in text or "目录联接" in text


def test_skill_review_checklist_and_principles() -> None:
    text = _text(SKILL)
    checklist = ["构图与落地", "遮挡关系", "边缘", "光影方向", "影调", "色彩与肤色", "阴影与接触", "质感", "身份与完整性"]
    for item in checklist:
        assert item in text, f"SKILL.md 复核清单缺少: {item}"
    assert text.index("最多 3 轮") > text.index("复核")
    assert "一轮只改一组" in text
    assert "宁轻勿重" in text
    assert "默认 0" in text or "默认不动" in text
    assert "width_ratio" not in text


def test_setup_bat_idempotent_no_model_download() -> None:
    raw = SETUP.read_bytes()
    text = raw.decode("utf-8")
    for item in (
        "chcp 65001", '"%~dp0.venv"', "requirements.txt", "if not exist", "python -m venv",
        "exit /b 0", "exit /b 1", "--upgrade pip", "import PIL, numpy, scipy, skimage",
    ):
        assert item in text, f"setup.bat 缺少: {item}"
    for forbidden in ("rembg", "birefnet", "huggingface", "rmdir ", "/s /q", "del "):
        assert forbidden.lower() not in text.lower(), f"setup.bat 不应包含: {forbidden}"
    assert raw.startswith(b"@echo off")


def test_docs_exist_cross_reference_and_consistent() -> None:
    spec, plan, adjustments = _text(SPEC), _text(PLAN), _text(ADJUSTMENTS)
    assert len(spec) > 2000 and len(plan) > 2000 and len(adjustments) > 1000
    for item in ("v1.3", "光源方位角", "scene", "halo_index", "预乘", "squash", "scene_warnings"):
        assert item in spec, f"设计文档缺少: {item}"
    for item in (
        "任务 18", "任务 23", "2026-12-18-darcy-person-picture-composite-skill-adjustments.md",
        "一轮只改一组", r"\.venv\Scripts\python.exe",
    ):
        assert item in plan, f"计划缺少: {item}"
    for item in ("P0", "P1", "P2"):
        assert item in adjustments, f"调整清单缺少: {item}"
    assert "2026-12-18-darcy-person-picture-composite-skill-design.md" in adjustments
