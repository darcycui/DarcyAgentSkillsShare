from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

SUPPORTED_EXTS = frozenset({".png", ".jpg", ".jpeg", ".webp"})


class CutoutError(Exception):
    """面向用户的抠图错误，消息为中文。"""


def validate_input(path: Path) -> None:
    """校验输入图片：扩展名、存在性、真实可解码。"""
    if path.suffix.lower() not in SUPPORTED_EXTS:
        raise CutoutError(
            f"不支持的格式: {path.suffix}，仅支持 png/jpg/jpeg/webp"
        )
    if not path.is_file():
        raise CutoutError(f"文件不存在: {path}")
    try:
        with Image.open(path) as image:
            image.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise CutoutError(f"无法读取图片: {path}") from exc


def _same_path(first: Path, second: Path) -> bool:
    return os.path.normcase(os.path.abspath(first)) == os.path.normcase(
        os.path.abspath(second)
    )


def default_output_dir() -> Path:
    """默认输出目录：当前工作目录的父目录下的 Output\\抠图。"""
    return Path.cwd().parent / "Output" / "抠图"


def build_output_path(
    input_path: Path,
    output_dir: Path | None,
    suffix: str,
    force: bool,
) -> Path:
    """计算输出路径：默认写到当前工作目录父目录的 Output\\抠图，加后缀，重名追加序号，绝不返回输入路径。"""
    directory = Path(output_dir) if output_dir is not None else default_output_dir()
    base = f"{input_path.stem}{suffix}"
    index = 1
    while True:
        name = f"{base}.png" if index == 1 else f"{base}_{index}.png"
        candidate = directory / name
        if not _same_path(candidate, input_path) and (
            force or not candidate.exists()
        ):
            return candidate
        index += 1


@dataclass(frozen=True)
class AlphaStats:
    width: int
    height: int
    opaque_ratio: float
    bbox: tuple[int, int, int, int] | None


def alpha_stats(image: Image.Image) -> AlphaStats:
    rgba = image.convert("RGBA")
    alpha = rgba.getchannel("A")
    total = rgba.width * rgba.height
    visible = total - alpha.histogram()[0]
    return AlphaStats(
        width=rgba.width,
        height=rgba.height,
        opaque_ratio=visible / total if total else 0.0,
        bbox=alpha.getbbox(),
    )


def alpha_warnings(stats: AlphaStats) -> list[str]:
    warnings: list[str] = []
    if stats.opaque_ratio < 0.01:
        warnings.append("警告: 主体占比低于 1%，可能没有抠出人物")
    if stats.opaque_ratio > 0.99:
        warnings.append("警告: 主体占比高于 99%，可能没有抠掉背景")
    return warnings


Remover = Callable[[Image.Image, bool], Image.Image]


@dataclass(frozen=True)
class ProcessResult:
    output_path: Path
    stats: AlphaStats
    warnings: list[str]


def _remove_quietly(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def process_one(
    input_path: Path,
    output_path: Path,
    remover: Remover,
    decontaminate: bool,
) -> ProcessResult:
    """处理单张图片：读入原图、调用抠图、原子写出透明 PNG；绝不修改输入文件。"""
    validate_input(input_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = output_path.with_name(output_path.name + ".tmp")

    try:
        with Image.open(input_path) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
        result = remover(image, decontaminate)
        rgba = result.convert("RGBA")
        if rgba.size != image.size:
            raise CutoutError("抠图结果尺寸与原图不一致")
        rgba.save(temp_path, format="PNG")
        os.replace(temp_path, output_path)
    except CutoutError:
        _remove_quietly(temp_path)
        raise
    except Exception as exc:
        _remove_quietly(temp_path)
        raise CutoutError(f"抠图失败: {exc}") from exc

    stats = alpha_stats(rgba)
    return ProcessResult(
        output_path=output_path,
        stats=stats,
        warnings=alpha_warnings(stats),
    )


def rembg_remover(model: str) -> Remover:
    """创建 rembg 抠图函数：会话只建一次，延迟导入避免单元测试依赖模型。"""
    from rembg import new_session, remove as rembg_remove

    session = new_session(model)

    def remover(image: Image.Image, decontaminate: bool) -> Image.Image:
        result = rembg_remove(
            image,
            session=session,
            decontaminate=decontaminate,
        )
        return result.convert("RGBA")

    return remover


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="人像抠图：把图片中的人物抠成透明背景 PNG（原图不会被修改）。"
    )
    parser.add_argument("inputs", nargs="+", help="一张或多张人像图片路径")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="输出目录（默认：当前工作目录的父目录\\Output\\抠图）",
    )
    parser.add_argument(
        "--model",
        default="birefnet-portrait",
        help="rembg 模型名（默认 birefnet-portrait）",
    )
    parser.add_argument(
        "--no-decontaminate",
        action="store_true",
        help="关闭边缘去色污染处理（默认开启）",
    )
    parser.add_argument(
        "--suffix",
        default="_抠图",
        help="输出文件名后缀（默认 _抠图）",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="允许覆盖已存在的输出文件（绝不覆盖原图）",
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    remover_factory: Callable[[str], Remover] | None = None,
) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass

    args = build_parser().parse_args(argv)
    factory = remover_factory or rembg_remover
    remover: Remover | None = None
    success = 0
    failed = 0

    for raw in args.inputs:
        input_path = Path(raw)
        try:
            validate_input(input_path)
            if remover is None:
                remover = factory(args.model)
            output_path = build_output_path(
                input_path,
                args.output_dir,
                args.suffix,
                args.force,
            )
            result = process_one(
                input_path,
                output_path,
                remover,
                not args.no_decontaminate,
            )
        except CutoutError as exc:
            failed += 1
            print(f"错误: {input_path}: {exc}")
            continue
        except Exception as exc:
            failed += 1
            print(f"错误: {input_path}: 未预期错误: {exc}")
            continue

        success += 1
        print(f"已保存: {result.output_path.resolve()}")
        print(
            f"尺寸: {result.stats.width}x{result.stats.height}，"
            f"主体占比: {result.stats.opaque_ratio:.1%}"
        )
        for warning in result.warnings:
            print(warning)

    if len(args.inputs) > 1:
        print(f"完成: {success} 成功, {failed} 失败")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
