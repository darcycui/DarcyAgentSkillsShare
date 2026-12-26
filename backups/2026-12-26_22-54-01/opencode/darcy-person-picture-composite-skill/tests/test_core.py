import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageCms

from scripts.core import (
    ColorContext, Layer, UserError, bbox_from_alpha, build_output_path, clip_rgb_hue_preserved,
    color_context, default_input_dir, default_output_dir, default_output_stem, lab_to_rgb,
    linear_to_srgb, load_rgb, parse_hex_color, rgb_to_lab, rgb_to_hex,
    save_png_atomic, sha256_file, skin_mask, srgb_to_linear, validate_background_file,
    validate_portrait_file, white_balance_gains,
)
from tests.helpers import person_rgba, solid_rgb, solid_rgba


def _save_rgb_with_srgb_icc(arr: np.ndarray, path: Path) -> None:
    img = Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8), "RGB")
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    img.save(path, icc_profile=icc)


def test_validate_portrait_rejects_opaque_png(tmp_path: Path) -> None:
    path = tmp_path / "不透明.png"
    Image.new("RGB", (16, 16), "white").save(path)
    with pytest.raises(UserError, match="透明背景"):
        validate_portrait_file(path)


def test_validate_portrait_rejects_fully_transparent_png(tmp_path: Path) -> None:
    path = tmp_path / "全透明.png"
    Image.new("RGBA", (16, 16), (0, 0, 0, 0)).save(path)
    with pytest.raises(UserError, match="全透明"):
        validate_portrait_file(path)


def test_validate_portrait_accepts_transparent_png(tmp_path: Path) -> None:
    path = tmp_path / "人像 图.png"
    rgba = person_rgba()
    Image.fromarray(np.clip(rgba * 255 + 0.5, 0, 255).astype(np.uint8), "RGBA").save(path)
    arr = validate_portrait_file(path)
    assert arr.dtype == np.float32 and arr.shape == rgba.shape
    assert arr[..., 3].min() == 0.0 and arr[..., 3].max() == 1.0


def test_validate_background_rejects_corrupt_file(tmp_path: Path) -> None:
    path = tmp_path / "broken.jpg"
    path.write_bytes(b"not an image")
    with pytest.raises(UserError, match="无法读取"):
        validate_background_file(path)


def test_load_rgb_with_srgb_icc_keeps_values(tmp_path: Path) -> None:
    arr = np.linspace(0.05, 0.95, 12, dtype=np.float32).reshape(2, 2, 3)
    path = tmp_path / "icc.png"
    _save_rgb_with_srgb_icc(arr, path)
    out = load_rgb(path)
    assert out.shape == (2, 2, 3) and out.dtype == np.float32
    assert np.allclose(out, arr, atol=1.0 / 255 + 1e-3)


def test_srgb_linear_roundtrip_and_known_values() -> None:
    x = np.array([0.0, 0.05, 0.2, 0.5, 0.8, 1.0], dtype=np.float32)
    assert np.allclose(linear_to_srgb(srgb_to_linear(x)), x, atol=1e-4)
    assert srgb_to_linear(np.array([0.0, 1.0], dtype=np.float32)) == pytest.approx([0.0, 1.0], abs=1e-6)
    assert srgb_to_linear(np.array([0.5], dtype=np.float32))[0] == pytest.approx(0.2140, abs=0.001)
    assert linear_to_srgb(np.array([0.2140], dtype=np.float32))[0] == pytest.approx(0.5, abs=0.001)


def test_white_balance_gains_direction() -> None:
    warm = white_balance_gains(60.0, 0.0)
    cool = white_balance_gains(-60.0, 0.0)
    magenta = white_balance_gains(0.0, 60.0)
    assert warm[0] > 1.0 > warm[2]
    assert cool[0] < 1.0 < cool[2]
    assert magenta[1] < 1.0


def test_clip_rgb_hue_preserved_scales_channels_together() -> None:
    out = clip_rgb_hue_preserved(np.array([[[1.5, 0.75, 0.3], [-0.2, 0.5, 0.5]]], dtype=np.float32))
    assert np.allclose(out[0, 0], (1.0, 0.5, 0.2), atol=1e-6)
    assert np.allclose(out[0, 1], (0.0, 0.5, 0.5), atol=1e-6)


def test_parse_hex_color_and_reject_bad_value() -> None:
    assert parse_hex_color("#FF8000") == pytest.approx((1.0, 128 / 255, 0.0))
    assert rgb_to_hex((1.0, 0.5, 0.0)) == "#FF8000"
    with pytest.raises(UserError, match="颜色"):
        parse_hex_color("FF8000")


def test_lab_roundtrip_is_stable() -> None:
    rgb = np.array([[[0.2, 0.5, 0.8], [0.8, 0.6, 0.5]]], dtype=np.float32)
    assert np.allclose(lab_to_rgb(rgb_to_lab(rgb)), rgb, atol=1e-3)


def test_skin_mask_detects_regular_warm_and_deep_skin_and_rejects_blue_grey() -> None:
    colors = [(0.80, 0.58, 0.47), (0.9, 0.55, 0.3), (0.2, 0.12, 0.08), (0.1, 0.2, 0.8), (0.5, 0.5, 0.5)]
    img = np.zeros((16, 16 * len(colors), 3), dtype=np.float32)
    for i, c in enumerate(colors):
        img[:, i * 16:(i + 1) * 16] = c
    mask = skin_mask(img)
    for i in range(3):
        assert mask[:, i * 16 + 4:i * 16 + 12].mean() > 0.6, colors[i]
    assert float(mask[:, 48:].max()) == 0.0


def test_skin_mask_does_not_bleed_into_adjacent_blue() -> None:
    img = np.zeros((8, 16, 3), dtype=np.float32)
    img[:, :8] = (0.80, 0.58, 0.47)
    img[:, 8:] = (0.10, 0.20, 0.80)
    mask = skin_mask(img)
    assert mask[:, :8].mean() > 0.6
    assert float(mask[:, 8:].max()) == 0.0


def test_bbox_ignores_faint_residue_and_tiny_islands() -> None:
    alpha = np.zeros((100, 120), dtype=np.float32)
    alpha[30:70, 40:80] = 1.0
    alpha[90, 110] = 0.02
    alpha[5:7, 5:7] = 1.0
    assert bbox_from_alpha(alpha) == (40, 30, 80, 70)
    assert bbox_from_alpha(np.zeros((10, 10), dtype=np.float32)) is None


def test_color_context_distinguishes_highlight_and_shadow_and_honors_mask() -> None:
    img = np.zeros((10, 10, 3), dtype=np.float32)
    img[:5] = (0.9, 0.8, 0.7)
    img[5:] = (0.1, 0.15, 0.3)
    ctx = color_context(img)
    assert isinstance(ctx, ColorContext)
    assert ctx.highlight_color[0] > ctx.highlight_color[2] + 0.1
    assert ctx.shadow_color[2] > ctx.shadow_color[0] + 0.1
    mask = np.zeros((10, 10), dtype=bool)
    mask[:, :5] = True
    img2 = img.copy()
    img2[:, :5] = (0.9, 0.8, 0.7)
    img2[:, 5:] = (0.1, 0.15, 0.3)
    ctx2 = color_context(img2, mask=mask)
    assert ctx2.dominant_color == pytest.approx((0.9, 0.8, 0.7), abs=1e-5)


def test_default_dirs_are_inside_skill_dir(tmp_path: Path) -> None:
    skill_dir = tmp_path / "OpenCode" / "人像合成skill"
    skill_dir.mkdir(parents=True)
    assert default_input_dir(skill_dir) == skill_dir.resolve() / "原图"
    assert default_output_dir(skill_dir) == skill_dir.resolve() / "Output"
    root = Path(__file__).resolve().parent.parent
    assert default_input_dir() == root / "原图"
    assert default_output_dir() == root / "Output"


def test_default_output_stem_strips_cutout_suffix() -> None:
    assert default_output_stem("P1056508_抠图.png", "P1033776.JPG") == "P1056508__P1033776_合成"
    assert default_output_stem("人像 A.png", "场景 图.jpg") == "人像 A__场景 图_合成"
    assert default_output_stem("_抠图.png", "场景 图.jpg") == "_抠图__场景 图_合成"
    assert default_output_stem("abc_抠图_抠图.png", "B.png") == "abc_抠图__B_合成"


def test_build_output_path_appends_sequence(tmp_path: Path) -> None:
    portrait = tmp_path / "素材" / "人像 A.png"
    bg = tmp_path / "素材" / "风景 图.jpg"
    out_dir = tmp_path / "Output"
    first = build_output_path(portrait, bg, None, False, out_dir)
    assert first == out_dir / "人像 A__风景 图_合成.png"
    first.parent.mkdir(parents=True)
    first.write_bytes(b"x")
    assert build_output_path(portrait, bg, None, False, out_dir) == out_dir / "人像 A__风景 图_合成_2.png"
    assert build_output_path(portrait, bg, None, True, out_dir) == first
    explicit = tmp_path / "指定.png"
    assert build_output_path(portrait, bg, explicit, False, out_dir) == explicit


def test_save_png_atomic_and_sha256(tmp_path: Path) -> None:
    out = tmp_path / "子目录" / "结果.png"
    save_png_atomic(solid_rgb(4, 4, (0.2, 0.4, 0.6)), out)
    assert out.exists() and not out.with_name(out.name + ".tmp").exists()
    loaded = load_rgb(out)
    assert loaded.shape == (4, 4, 3) and np.allclose(loaded, (0.2, 0.4, 0.6), atol=1 / 255 + 1e-3)
    digest = sha256_file(out)
    assert len(digest) == 64 and digest == sha256_file(out)
