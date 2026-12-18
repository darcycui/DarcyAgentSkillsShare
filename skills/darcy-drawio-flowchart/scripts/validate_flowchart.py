#!/usr/bin/env python3
"""Validate a draw.io flowchart against the darcy-drawio-flowchart spec.

Usage:
    python3 validate_flowchart.py FILE.drawio [--page N] [--strict]
        [--allow-transparent-background]

Exit codes: 0 = no errors, 1 = errors (or warnings with --strict), 2 = parse error.
"""

from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from dump_flowchart_styles import collect, font_size, load_model, style_map, style_value

TOLERANCE = 2.0

PROCESS_PALETTES = {
    ("#f5f5f5", "#666666"),
    ("#dae8fc", "#6c8ebf"),
    ("#d5e8d4", "#82b366"),
    ("#f8cecc", "#b85450"),
    ("#fff2cc", "#d6b656"),
}
PROCESS_HEIGHTS = (50.0, 68.0, 80.0, 98.0)
MAIN_KINDS = ("start-end", "process", "decision", "io")


def as_number(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def approx(value: Any, expected: float, tolerance: float = TOLERANCE) -> bool:
    numeric = as_number(value)
    return numeric is not None and abs(numeric - expected) <= tolerance


def in_heights(value: Any) -> bool:
    numeric = as_number(value)
    return numeric is not None and any(abs(numeric - height) <= TOLERANCE for height in PROCESS_HEIGHTS)


def validate(
    model: ET.Element,
    data: dict[str, list[dict[str, Any]]],
    strict: bool,
    allow_transparent_background: bool,
) -> int:
    errors: list[str] = []
    warnings: list[str] = []

    def error(message: str) -> None:
        errors.append(message)

    def warn(message: str) -> None:
        warnings.append(message)

    graph_root = model.find("root")
    if graph_root is None:
        print("ERROR: mxGraphModel has no <root>")
        return 1

    root_ids = [child.get("id") for child in graph_root]
    if "0" not in root_ids or "1" not in root_ids:
        error('root layer cells id="0" and id="1" must exist')

    seen: set[str] = set()
    duplicates: set[str] = set()
    for element in graph_root.iter():
        cid = element.get("id")
        if not cid:
            continue
        if cid in seen:
            duplicates.add(cid)
        seen.add(cid)
    for cid in sorted(duplicates):
        error(f"duplicate cell id: {cid}")

    background = (model.get("background") or "").strip()
    if not background:
        message = (
            'mxGraphModel must set background="#ffffff"; '
            "without it the SVG export stays transparent"
        )
        if allow_transparent_background:
            warn(message)
        else:
            error(message)
    elif background.lower() not in ("#ffffff", "#fff", "white"):
        error(f'mxGraphModel background must be "#ffffff", got "{background}"')

    vertices = data["vertices"]
    edges = data["edges"]
    vertex_ids = {vertex["id"] for vertex in vertices}

    if not vertices:
        error("no flowchart vertices found")
    if not edges:
        error("no flow edges found")

    for vertex in vertices:
        kind = vertex["kind"]
        style = vertex["style"]
        tokens = style_map(style)
        geo = vertex["geometry"]
        width = geo.get("width")
        height = geo.get("height")
        label = vertex["text"] or vertex["id"]
        size = vertex["font_size"]
        fill = tokens.get("fillColor")
        stroke = tokens.get("strokeColor")

        if kind == "start-end":
            if style.split(";")[0] != "ellipse":
                error(f"start/end [{label}] must use ellipse")
            if tokens.get("shapeInside") != "1":
                error(f"start/end [{label}] must set shapeInside=1")
            if not approx(width, 120) or not approx(height, 80):
                warn(f"start/end [{label}] size {width}x{height} (example 120x80)")
            if fill != "#f5f5f5":
                warn(f"start/end [{label}] fillColor={fill or 'default'} (example #f5f5f5)")
            if stroke != "#666666":
                warn(f"start/end [{label}] strokeColor={stroke or 'default'} (example #666666)")
            if tokens.get("fontColor") != "#333333":
                warn(f"start/end [{label}] fontColor={tokens.get('fontColor') or 'default'} (example #333333)")
            if size != 16:
                warn(f"start/end [{label}] font size {size or 'default'} (example 16px)")

        elif kind == "process":
            if tokens.get("rounded") != "1":
                error(f"process [{label}] must use rounded=1")
            if tokens.get("roundedPerimeter") != "1":
                error(f"process [{label}] must use roundedPerimeter=1")
            if not fill or not stroke:
                error(f"process [{label}] must set both fillColor and strokeColor")
            elif (fill, stroke) not in PROCESS_PALETTES:
                warn(f"process [{label}] color pair {fill}/{stroke} is outside the palette")
            if not approx(width, 350):
                warn(f"process [{label}] width {width} (example 350)")
            if not in_heights(height):
                warn(f"process [{label}] height {height} (example 50/68/80/98)")
            if size != 16:
                warn(f"process [{label}] font size {size or 'default'} (example 16px)")

        elif kind == "decision":
            if style.split(";")[0] != "rhombus":
                error(f"decision [{label}] must use rhombus")
            if tokens.get("shapeInside") != "1":
                error(f"decision [{label}] must set shapeInside=1")
            if not approx(width, 185) or not approx(height, 150):
                warn(f"decision [{label}] size {width}x{height} (example 185x150)")
            if fill not in (None, "", "default", "none", "#ffffff"):
                warn(f"decision [{label}] uses custom fill {fill} (example keeps default white)")
            if stroke not in (None, "", "default", "#000000"):
                warn(f"decision [{label}] uses custom stroke {stroke} (example keeps default black)")
            if size != 16:
                warn(f"decision [{label}] font size {size or 'default'} (example 16px)")

        elif kind == "io":
            if tokens.get("shape") != "parallelogram":
                error(f"I/O [{label}] must use shape=parallelogram")
            if tokens.get("perimeter") != "parallelogramPerimeter":
                warn(f"I/O [{label}] missing perimeter=parallelogramPerimeter")
            if tokens.get("fixedSize") != "1":
                warn(f"I/O [{label}] missing fixedSize=1")
            if tokens.get("size") != "20":
                warn(f"I/O [{label}] size={tokens.get('size') or 'default'} (example 20)")
            if not approx(width, 240):
                warn(f"I/O [{label}] width {width} (example 240)")
            if not (approx(height, 60) or approx(height, 68)):
                warn(f"I/O [{label}] height {height} (example 60/68)")
            if fill != "#f5f5f5":
                warn(f"I/O [{label}] fillColor={fill or 'default'} (example #f5f5f5)")
            if stroke != "#666666":
                warn(f"I/O [{label}] strokeColor={stroke or 'default'} (example #666666)")
            if size != 16:
                warn(f"I/O [{label}] font size {size or 'default'} (example 16px)")

        elif kind == "branch-label":
            if fill not in (None, "", "none"):
                warn(f"branch label [{label}] should have fillColor=none")
            if stroke not in (None, "", "none"):
                warn(f"branch label [{label}] should have strokeColor=none")
            if size != 12:
                warn(f"branch label [{label}] font size {size or 'default'} (example 12px)")
            if not approx(width, 60) or not approx(height, 30):
                warn(f"branch label [{label}] size {width}x{height} (example 60x30)")

        elif kind == "phase-label":
            if fill != "#f8cecc" or stroke != "#b85450":
                warn(f"phase label [{label}] colors {fill}/{stroke} (example #f8cecc/#b85450)")
            if size != 16:
                warn(f"phase label [{label}] font size {size or 'default'} (example 16px)")
            if not approx(width, 185) or not approx(height, 30):
                warn(f"phase label [{label}] size {width}x{height} (example 185x30)")

        else:
            warn(f"unclassified vertex [{label}] style={style}")

    incoming: dict[str, int] = {vertex_id: 0 for vertex_id in vertex_ids}
    outgoing: dict[str, int] = {vertex_id: 0 for vertex_id in vertex_ids}

    for edge in edges:
        source = edge["source"]
        target = edge["target"]
        style = edge["style"]
        tokens = style_map(style)
        label = edge["label"]
        edge_name = f"edge {edge['id']}"

        if not source or not target:
            error(f"{edge_name} must have both source and target")
        if source and source not in vertex_ids:
            error(f"{edge_name} source {source} is not a vertex")
        if target and target not in vertex_ids:
            error(f"{edge_name} target {target} is not a vertex")
        if source in incoming:
            outgoing[source] += 1
        if target in incoming:
            incoming[target] += 1

        if tokens.get("edgeStyle") != "orthogonalEdgeStyle":
            error(f"{edge_name} must use edgeStyle=orthogonalEdgeStyle")
        if tokens.get("rounded") != "0":
            warn(f"{edge_name} should use rounded=0")
        if tokens.get("orthogonalLoop") != "1":
            warn(f"{edge_name} should use orthogonalLoop=1")
        if tokens.get("html") != "1":
            warn(f"{edge_name} should use html=1")
        if tokens.get("defaultLabelBackgroundColor") not in ("page", "none"):
            warn(f"{edge_name} should use defaultLabelBackgroundColor=page")
        if tokens.get("endArrow") in ("none", "open"):
            warn(f"{edge_name} endArrow={tokens['endArrow']} (example uses the default block arrow)")
        if label:
            warn(f"{edge_name} has an edge label; use a separate 12px text cell instead")
        if edge["geometry"].get("relative") != "1":
            error(f"{edge_name} geometry must be relative=1")

    for vertex in vertices:
        kind = vertex["kind"]
        if kind not in MAIN_KINDS:
            continue
        cid = vertex["id"]
        label = vertex["text"] or cid
        text = label.lower()
        is_start = "开始" in label or "start" in text
        is_end = "结束" in label or "end" in text
        if is_start and outgoing[cid] == 0:
            error(f"start [{label}] has no outgoing edge")
        if is_end and incoming[cid] == 0:
            error(f"end [{label}] has no incoming edge")
        if not (is_start or is_end):
            if incoming[cid] == 0:
                warn(f"{kind} [{label}] has no incoming edge")
            if outgoing[cid] == 0:
                warn(f"{kind} [{label}] has no outgoing edge")
        if kind == "decision" and outgoing[cid] < 2:
            warn(f"decision [{label}] has {outgoing[cid]} outgoing edge(s); a boolean branch needs 2")

    if strict and warnings:
        errors.extend(f"(strict) {warning}" for warning in warnings)
        warnings = []

    for message in errors:
        print(f"ERROR: {message}")
    for message in warnings:
        print(f"WARN:  {message}")
    print(f"Result: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 0 if not errors else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="path to a .drawio file")
    parser.add_argument("--page", type=int, default=0, help="diagram page index (default 0)")
    parser.add_argument("--strict", action="store_true", help="treat warnings as errors")
    parser.add_argument(
        "--allow-transparent-background",
        action="store_true",
        help="downgrade a missing background to a warning",
    )
    args = parser.parse_args(argv)

    try:
        model, _ = load_model(args.file, args.page)
        data = collect(model)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    return validate(model, data, args.strict, args.allow_transparent_background)


if __name__ == "__main__":
    raise SystemExit(main())