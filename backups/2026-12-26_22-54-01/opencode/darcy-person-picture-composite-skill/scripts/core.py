"""共享核心：I/O、ICC→sRGB、线性光与限幅、颜色换算、肤色蒙版、包围盒与数据类。"""

from __future__ import annotations

import hashlib
import io
import os
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError
from scipy import ndimage
from skimage import color as skcolor

SUPPORTED_BG_EXTS = frozenset({".png", ".jpg", ".jpeg", ".webp"})

_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


class UserError(Exception):
    """面向用户的中文错误。"""


@dataclass(frozen=True)
class ColorContext:
    highlight_color: tuple[float, float, float]
    shadow_color: tuple[float, float, float]
    dominant_color: tuple[float, float, float]


@dataclass(frozen=True)
class Layer:
    rgba: np.ndarray
    x: int
    y: int


@dataclass(frozen=True)
class ShadowField:
    atten: np.ndarray
    x: int
    y: int


@dataclass(frozen=True)
class ShadowLayers:
    attenuation: ShadowField | None
    reflection: Layer | None


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _to_srgb_image(img: Image.Image, want_alpha: bool) -> Image.Image:
    """把已解码的 PIL 图像统一转成 sRGB 编码的 RGB / RGBA 图像。"""
    # 16 位灰度先按 65535 归一化再转 8 位
    if img.mode.startswith("I;16") or img.mode == "I":
        arr = np.asarray(img).astype(np.float32) / 65535.0
        arr8 = np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8)
        img = Image.fromarray(arr8, "L")

    # 统一先转为 RGB / RGBA，确保 alpha 与颜色通道分离
    target_mode = "RGBA" if want_alpha else "RGB"
    if img.mode != target_mode:
        if want_alpha and img.mode in ("P", "PA", "LA", "L", "RGB", "1"):
            img = img.convert("RGBA")
        else:
            img = img.convert(target_mode)

    icc = img.info.get("icc_profile")
    if not icc:
        return img

    try:
        src_profile = ImageCms.ImageCmsProfile(io.BytesIO(icc))
        srgb_profile = ImageCms.createProfile("sRGB")
        if img.mode == "RGBA":
            rgb = img.convert("RGB")
            alpha = img.getchannel("A")
            converted = ImageCms.profileToProfile(
                rgb, src_profile, srgb_profile, outputMode="RGB"
            )
            red, green, blue = converted.split()
            return Image.merge("RGBA", (red, green, blue, alpha))
        converted = ImageCms.profileToProfile(
            img, src_profile, srgb_profile, outputMode="RGB"
        )
        return converted
    except Exception as exc:  # PIL 的 ICC 异常类型随版本变化，统一转成用户错误
        raise UserError("无法读取图片: ICC 色彩配置转换失败") from exc


def _decode_image(path: Path, want_alpha: bool) -> np.ndarray:
    try:
        with Image.open(path) as raw:
            raw.load()
            img = ImageOps.exif_transpose(raw)
            img = _to_srgb_image(img, want_alpha)
            arr = np.asarray(img, dtype=np.float32) / 255.0
            channels = 4 if want_alpha else 3
            if arr.ndim == 2:
                arr = np.repeat(arr[..., None], channels, axis=-1)
            if arr.shape[-1] != channels:
                arr = arr[..., :channels]
            return np.ascontiguousarray(arr, dtype=np.float32)
    except UserError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise UserError(f"无法读取图片: {path}") from exc


def load_rgba(path: Path) -> np.ndarray:
    return _decode_image(Path(path), want_alpha=True)


def load_rgb(path: Path) -> np.ndarray:
    return _decode_image(Path(path), want_alpha=False)


def validate_portrait_file(path: Path) -> np.ndarray:
    path = Path(path)
    if path.suffix.lower() != ".png":
        raise UserError(f"人像图片必须是带透明背景的 PNG 文件: {path}")
    if not path.is_file():
        raise UserError(f"无法读取图片: {path}")
    arr = load_rgba(path)
    alpha = arr[..., 3]
    if float(alpha.min()) >= 1.0:
        raise UserError(f"人像图片没有透明背景（整张图不透明）: {path}")
    if float(alpha.max()) <= 0.0:
        raise UserError(f"人像图片是全透明的，无法使用: {path}")
    return arr


def validate_background_file(path: Path) -> np.ndarray:
    path = Path(path)
    if path.suffix.lower() not in SUPPORTED_BG_EXTS:
        raise UserError(
            f"不支持的背景图片格式: {path.suffix}，仅支持 png/jpg/jpeg/webp"
        )
    if not path.is_file():
        raise UserError(f"无法读取图片: {path}")
    return load_rgb(path)


def save_png_atomic(rgb: np.ndarray, output_path: Path) -> None:
    output_path = Path(output_path)
    arr = np.asarray(rgb, dtype=np.float32)
    if arr.ndim != 3 or arr.shape[-1] != 3:
        raise UserError("保存失败: 输出图像必须是 RGB 三通道")
    data = np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = output_path.with_name(output_path.name + ".tmp")
    try:
        Image.fromarray(data, "RGB").save(tmp_path, format="PNG")
        os.replace(tmp_path, output_path)
    except Exception as exc:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise UserError(f"无法保存输出图片: {output_path}（{exc}）") from exc


def _skill_root(skill_dir: Path | None = None) -> Path:
    """技能目录真实路径：显式传入优先，否则取本文件所在技能目录并解析链接/Junction。"""
    if skill_dir is not None:
        return Path(skill_dir).resolve()
    return Path(__file__).resolve().parent.parent


def default_input_dir(skill_dir: Path | None = None) -> Path:
    """默认输入（原图）目录：技能目录真实路径下的 原图。"""
    return _skill_root(skill_dir) / "原图"


def default_output_dir(skill_dir: Path | None = None) -> Path:
    """默认成品输出目录：技能目录真实路径下的 Output。"""
    return _skill_root(skill_dir) / "Output"


def default_output_stem(
    portrait_path: Path | str, background_path: Path | str
) -> str:
    """默认成品文件主名：<A主名去掉末尾_抠图>__<B主名>_合成。"""
    portrait_stem = Path(portrait_path).stem
    suffix = "_抠图"
    if portrait_stem.endswith(suffix) and len(portrait_stem) > len(suffix):
        portrait_stem = portrait_stem[: -len(suffix)]
    return f"{portrait_stem}__{Path(background_path).stem}_合成"


def build_output_path(
    portrait_path: Path | str,
    background_path: Path | str,
    output: Path | None = None,
    force: bool = False,
    output_dir: Path | None = None,
) -> Path:
    """计算输出路径：显式 output 优先；否则写到默认输出目录并自动追加序号。"""
    if output is not None:
        return Path(output)
    directory = Path(output_dir) if output_dir is not None else default_output_dir()
    stem = default_output_stem(portrait_path, background_path)
    candidate = directory / f"{stem}.png"
    if force:
        return candidate
    index = 2
    while candidate.exists():
        candidate = directory / f"{stem}_{index}.png"
        index += 1
    return candidate


def parse_hex_color(value: str) -> tuple[float, float, float]:
    if not isinstance(value, str) or not _HEX_COLOR_RE.match(value.strip()):
        raise UserError(f"颜色格式不正确: {value!r}，应为 #RRGGBB")
    text = value.strip()
    return (
        int(text[1:3], 16) / 255.0,
        int(text[3:5], 16) / 255.0,
        int(text[5:7], 16) / 255.0,
    )


def rgb_to_hex(rgb: tuple[float, float, float]) -> str:
    channels = [int(np.clip(round(float(c) * 255.0), 0, 255)) for c in rgb[:3]]
    return f"#{channels[0]:02X}{channels[1]:02X}{channels[2]:02X}"


_SRGB_LUT_SIZE = 1 << 18
_SRGB_LUT_SCALE = np.float32(_SRGB_LUT_SIZE - 1)
_SRGB_LUT_X = np.linspace(0.0, 1.0, _SRGB_LUT_SIZE, dtype=np.float64)
_SRGB_TO_LINEAR_LUT = np.where(
    _SRGB_LUT_X <= 0.04045,
    _SRGB_LUT_X / 12.92,
    ((_SRGB_LUT_X + 0.055) / 1.055) ** 2.4,
).astype(np.float32)
_LINEAR_TO_SRGB_LUT = np.where(
    _SRGB_LUT_X <= 0.0031308,
    _SRGB_LUT_X * 12.92,
    1.055 * np.power(_SRGB_LUT_X, 1.0 / 2.4) - 0.055,
).astype(np.float32)


def srgb_to_linear(x: np.ndarray) -> np.ndarray:
    arr = np.asarray(x, dtype=np.float32)
    clipped = np.clip(arr, 0.0, 1.0)
    idx = np.empty(clipped.shape, dtype=np.int32)
    np.multiply(clipped, _SRGB_LUT_SCALE, out=idx, casting="unsafe")
    return _SRGB_TO_LINEAR_LUT[idx]


def linear_to_srgb(x: np.ndarray) -> np.ndarray:
    arr = np.asarray(x, dtype=np.float32)
    clipped = np.clip(arr, 0.0, 1.0)
    idx = np.empty(clipped.shape, dtype=np.int32)
    np.multiply(clipped, _SRGB_LUT_SCALE, out=idx, casting="unsafe")
    return _LINEAR_TO_SRGB_LUT[idx]


def white_balance_gains(
    temperature: float, tint: float
) -> tuple[float, float, float]:
    gr = float(2.0 ** (float(temperature) / 150.0))
    gb = float(2.0 ** (-float(temperature) / 150.0))
    gg = float(2.0 ** (-float(tint) / 200.0))
    return (gr, gg, gb)


def clip_rgb_hue_preserved(rgb: np.ndarray) -> np.ndarray:
    out = np.array(rgb, dtype=np.float32, copy=True)
    np.maximum(out, 0.0, out=out)
    r = out[..., 0]
    g = out[..., 1]
    b = out[..., 2]
    max_channel = np.maximum(np.maximum(r, g), b)
    over = max_channel > 1.0
    if over.any():
        scale = np.ones_like(max_channel)
        np.divide(1.0, max_channel, out=scale, where=over)
        out[..., 0] = r * scale
        out[..., 1] = g * scale
        out[..., 2] = b * scale
    return out.astype(np.float32, copy=False)


_RGB_TO_XYZ = np.array(
    [
        [0.412453, 0.357580, 0.180423],
        [0.212671, 0.715160, 0.072169],
        [0.019334, 0.119193, 0.950227],
    ],
    dtype=np.float32,
)
_XYZ_TO_RGB = np.array(
    [
        [3.24048134, -1.53715152, -0.49853633],
        [-0.96925495, 1.87599, 0.04155593],
        [0.05564664, -0.20404134, 1.05731107],
    ],
    dtype=np.float32,
)
_LAB_WHITE = np.array([0.95047, 1.0, 1.08883], dtype=np.float32)
_LAB_WHITE_INV = (1.0 / _LAB_WHITE).astype(np.float32)


def _lab_f_forward(v: np.ndarray) -> np.ndarray:
    out = v * np.float32(7.787)
    out += np.float32(16.0 / 116.0)
    mask = v > np.float32(0.008856)
    np.cbrt(v, out=out, where=mask)
    return out


def _lab_f_inverse(f: np.ndarray) -> np.ndarray:
    out = (f - np.float32(16.0 / 116.0)) * np.float32(1.0 / 7.787)
    mask = f > np.float32(0.2068966)
    np.power(f, 3.0, out=out, where=mask)
    return out


def rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    arr = np.clip(np.asarray(rgb, dtype=np.float32), 0.0, 1.0)
    lin = srgb_to_linear(arr)
    shape = lin.shape
    xyz = (lin.reshape(-1, 3) @ _RGB_TO_XYZ.T).reshape(shape) * _LAB_WHITE_INV
    fx = _lab_f_forward(xyz[..., 0])
    fy = _lab_f_forward(xyz[..., 1])
    fz = _lab_f_forward(xyz[..., 2])
    out = np.empty(shape, dtype=np.float32)
    out[..., 0] = 116.0 * fy - 16.0
    out[..., 1] = 500.0 * (fx - fy)
    out[..., 2] = 200.0 * (fy - fz)
    return out


def lab_to_rgb(lab: np.ndarray) -> np.ndarray:
    arr = np.asarray(lab, dtype=np.float32)
    fy = (arr[..., 0] + 16.0) * np.float32(1.0 / 116.0)
    fx = arr[..., 1] * np.float32(1.0 / 500.0) + fy
    fz = fy - arr[..., 2] * np.float32(1.0 / 200.0)
    np.maximum(fz, 0.0, out=fz)
    shape = arr.shape
    xyz = np.empty(shape, dtype=np.float32)
    xyz[..., 0] = _lab_f_inverse(fx) * _LAB_WHITE[0]
    xyz[..., 1] = _lab_f_inverse(fy) * _LAB_WHITE[1]
    xyz[..., 2] = _lab_f_inverse(fz) * _LAB_WHITE[2]
    lin = (xyz.reshape(-1, 3) @ _XYZ_TO_RGB.T).reshape(shape)
    return linear_to_srgb(lin)


def skin_mask(rgb: np.ndarray) -> np.ndarray:
    arr = np.clip(np.asarray(rgb, dtype=np.float32), 0.0, 1.0)
    # skimage 的 rgb2ycbcr 对浮点输入返回 0~255 量纲，这里归一化到 0~1
    ycbcr = skcolor.rgb2ycbcr(arr) / 255.0
    cb = ycbcr[..., 1]
    cr = ycbcr[..., 2]
    hard = (
        (cb >= 0.28)
        & (cb <= 0.56)
        & (cr >= 0.50)
        & (cr <= 0.74)
        & (cr > cb + 0.02)
    )
    structure = np.ones((3, 3), dtype=bool)
    hard = ndimage.binary_opening(hard, structure=structure)
    labels, count = ndimage.label(hard, structure=structure)
    if count > 0:
        sizes = np.bincount(labels.ravel())
        sizes[0] = 0
        max_size = int(sizes.max())
        keep = np.zeros(count + 1, dtype=bool)
        for label_id in range(1, count + 1):
            if sizes[label_id] >= 0.05 * max_size:
                keep[label_id] = True
        hard = keep[labels]
    soft = ndimage.gaussian_filter(hard.astype(np.float32), sigma=1.0)
    return (soft * hard.astype(np.float32)).astype(np.float32)


def bbox_from_alpha(alpha: np.ndarray) -> tuple[int, int, int, int] | None:
    arr = np.asarray(alpha, dtype=np.float32)
    binary = arr >= (128.0 / 255.0)
    labels, count = ndimage.label(binary)
    if count == 0:
        return None
    sizes = np.bincount(labels.ravel())
    sizes[0] = 0
    max_size = int(sizes.max())
    if max_size <= 0:
        return None
    keep = np.zeros(count + 1, dtype=bool)
    for label_id in range(1, count + 1):
        if sizes[label_id] >= 0.01 * max_size:
            keep[label_id] = True
    mask = keep[labels]
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return None
    return (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)


def color_context(
    rgb: np.ndarray, mask: np.ndarray | None = None
) -> ColorContext:
    arr = np.asarray(rgb, dtype=np.float32)
    if arr.ndim != 3 or arr.shape[-1] < 3:
        raise UserError("颜色分析失败: 输入必须是 RGB 图像")
    rgb_part = arr[..., :3]
    if mask is not None:
        m = np.asarray(mask, dtype=bool)
        if m.shape != rgb_part.shape[:2]:
            raise UserError("颜色分析失败: 蒙版尺寸与图片不一致")
        pixels = rgb_part[m]
    else:
        pixels = rgb_part.reshape(-1, 3)
    if pixels.size == 0:
        zero = (0.0, 0.0, 0.0)
        return ColorContext(highlight_color=zero, shadow_color=zero, dominant_color=zero)
    luminance = (
        0.2126 * pixels[:, 0] + 0.7152 * pixels[:, 1] + 0.0722 * pixels[:, 2]
    )
    order = np.argsort(luminance, kind="stable")
    n = len(pixels)
    k = max(1, n // 4)
    highlight = pixels[order[-k:]].mean(axis=0)
    shadow = pixels[order[:k]].mean(axis=0)
    dominant = pixels.mean(axis=0)
    return ColorContext(
        highlight_color=tuple(float(c) for c in highlight),
        shadow_color=tuple(float(c) for c in shadow),
        dominant_color=tuple(float(c) for c in dominant),
    )
