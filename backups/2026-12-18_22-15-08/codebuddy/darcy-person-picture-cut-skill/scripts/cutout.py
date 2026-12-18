"""人像抠图 CLI：把人像主体抠出，输出透明背景 PNG，原图保留不动。"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

from PIL import Image
from rembg import new_session, remove

SUPPORTED_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
DEFAULT_MODEL = "u2net_human_seg"
DEFAULT_MIN_SUBJECT_RATIO = 0.05
DEFAULT_FG_THRESHOLD = 240
DEFAULT_BG_THRESHOLD = 10
DEFAULT_ERODE_SIZE = 10


class NoPortraitError(Exception):
    """图片主体占比低于阈值，判定为风景图，不进行抠图。"""


def subject_ratio(result: Image.Image) -> float:
    """统计抠图结果中 alpha>127 的不透明主体像素占比。"""
    alpha = result.getchannel("A")
    total = result.width * result.height
    opaque = sum(1 for p in alpha.get_flattened_data() if p > 127)
    return opaque / total if total else 0.0


def is_supported(path: Path) -> bool:
    """扩展名大小写不敏感地判断是否为支持的图片格式。"""
    return path.suffix.lower() in SUPPORTED_SUFFIXES


def output_path_for(input_path: Path) -> Path:
    """输出路径 = 输入图片同目录/output/<原文件名主干>.png。"""
    return input_path.parent / "output" / f"{input_path.stem}.png"


def sha256(path: Path) -> str:
    """流式计算文件 SHA-256，用于校验原图未被改动。"""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def remove_background(input_path: Path, output_path: Path, session=None) -> Path:
    """调用 rembg 抠图并保存为 RGBA PNG；推理部分由测试 mock。"""
    with Image.open(input_path) as image:
        result = remove(image, session=session)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    result.save(output_path, format="PNG")
    return output_path


def load_session(model: str):
    """创建 rembg session；测试中被 mock 以避免加载模型。"""
    return new_session(model)


def cutout(input_path: Path, model: str = DEFAULT_MODEL,
           min_subject_ratio: float = DEFAULT_MIN_SUBJECT_RATIO,
           alpha_matting: bool = True,
           fg_threshold: int = DEFAULT_FG_THRESHOLD,
           bg_threshold: int = DEFAULT_BG_THRESHOLD,
           erode_size: int = DEFAULT_ERODE_SIZE) -> Path:
    """校验输入 → 加载模型 → 推理（含 alpha matting）→ 判定占比 → 人像保存/风景跳过 → 复核哈希。"""
    if not input_path.is_file():
        raise FileNotFoundError(f"输入图片不存在: {input_path}")
    if not is_supported(input_path):
        raise ValueError(f"不支持的图片格式: {input_path.suffix}（支持: png/jpg/jpeg/webp）")

    output_path = output_path_for(input_path)
    original_hash = sha256(input_path)
    session = load_session(model)
    with Image.open(input_path) as image:
        result = remove(
            image,
            session=session,
            alpha_matting=alpha_matting,
            alpha_matting_foreground_threshold=fg_threshold,
            alpha_matting_background_threshold=bg_threshold,
            alpha_matting_erode_size=erode_size,
        )
    if subject_ratio(result) < min_subject_ratio:
        raise NoPortraitError("未检测到人像主体，已跳过")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    result.save(output_path, format="PNG")
    if sha256(input_path) != original_hash:
        raise RuntimeError(f"原图被意外修改: {input_path}")
    return output_path


def main(argv: list[str] | None = None) -> int:
    """命令行入口：0=成功，2=输入错误，3=风景跳过，1=其他失败。"""
    parser = argparse.ArgumentParser(description="人像抠图：输出透明背景 PNG，原图保留不动")
    parser.add_argument("input", type=Path, help="输入人像图片路径")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="rembg 模型名（默认 u2net_human_seg）")
    parser.add_argument("--min-subject-ratio", type=float, default=DEFAULT_MIN_SUBJECT_RATIO,
                        help="人像主体占比阈值，低于此值判为风景图并跳过（默认 0.05）")
    parser.add_argument("--no-alpha-matting", dest="alpha_matting", action="store_false",
                        default=True, help="关闭 alpha matting 边缘精修（默认开启）")
    parser.add_argument("--fg-threshold", type=int, default=DEFAULT_FG_THRESHOLD,
                        help=f"alpha matting 前景阈值（默认 {DEFAULT_FG_THRESHOLD}）")
    parser.add_argument("--bg-threshold", type=int, default=DEFAULT_BG_THRESHOLD,
                        help=f"alpha matting 背景阈值（默认 {DEFAULT_BG_THRESHOLD}）")
    parser.add_argument("--erode-size", type=int, default=DEFAULT_ERODE_SIZE,
                        help=f"alpha matting 腐蚀尺寸（默认 {DEFAULT_ERODE_SIZE}）")
    args = parser.parse_args(argv)
    try:
        result = cutout(
            args.input, args.model, args.min_subject_ratio,
            args.alpha_matting, args.fg_threshold, args.bg_threshold, args.erode_size,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 2
    except NoPortraitError as exc:
        print(str(exc), file=sys.stdout)
        return 3
    except Exception as exc:
        print(f"抠图失败: {exc}", file=sys.stderr)
        return 1
    print(f"抠图完成: {result}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
