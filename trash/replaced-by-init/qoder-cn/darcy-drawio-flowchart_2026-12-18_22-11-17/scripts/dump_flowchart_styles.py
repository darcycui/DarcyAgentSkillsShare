#!/usr/bin/env python3
"""Inventory the flowchart elements and styles in a .drawio file.

Usage:
    python3 dump_flowchart_styles.py FILE.drawio [--json] [--page N]

Handles both uncompressed <mxGraphModel> files and draw.io's compressed
<diagram> payload (base64 + raw deflate + URL encoding).
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import re
import sys
import urllib.parse
import zlib
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

KIND_ORDER = [
    "start-end",
    "process",
    "decision",
    "io",
    "branch-label",
    "phase-label",
    "other",
]


def decompress_diagram(diagram: ET.Element) -> ET.Element:
    model = diagram.find("mxGraphModel")
    if model is not None:
        return model

    text = (diagram.text or "").strip()
    if not text:
        raise ValueError("diagram has no mxGraphModel and no payload text")
    try:
        raw = base64.b64decode(text)
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"diagram payload is not base64: {exc}") from exc

    xml_text = None
    for decompress in (
        lambda data: zlib.decompress(data, -15),
        lambda data: zlib.decompress(data),
    ):
        try:
            xml_text = decompress(raw).decode("utf-8")
            break
        except Exception:  # noqa: BLE001
            continue
    if xml_text is None:
        xml_text = text
    return ET.fromstring(urllib.parse.unquote(xml_text))


def load_model(path: Path, page_index: int) -> tuple[ET.Element, str]:
    root = ET.parse(path).getroot()
    if root.tag == "mxGraphModel":
        return root, path.stem

    diagrams = root.findall("diagram")
    if not diagrams:
        raise ValueError("no <diagram> elements found")
    if page_index < 0 or page_index >= len(diagrams):
        raise ValueError(f"page index {page_index} out of range (0..{len(diagrams) - 1})")
    diagram = diagrams[page_index]
    return decompress_diagram(diagram), diagram.get("name") or f"page-{page_index + 1}"


def style_map(style: str | None) -> dict[str, str]:
    result: dict[str, str] = {}
    for part in (style or "").split(";"):
        if not part:
            continue
        if "=" in part:
            key, value = part.split("=", 1)
            result[key] = value
        else:
            result[part] = "1"
    return result


def style_value(style: str | None, key: str, default: str = "") -> str:
    return style_map(style).get(key, default)


def number(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def fmt_number(value: Any) -> str:
    if value is None:
        return "?"
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return str(value)
    return str(int(numeric)) if numeric.is_integer() else f"{numeric:g}"


def geometry(cell: ET.Element) -> dict[str, Any]:
    geo = cell.find("mxGeometry")
    result: dict[str, Any] = {"relative": None, "points": []}
    if geo is None:
        return result
    for key in ("x", "y", "width", "height", "relative"):
        value = geo.get(key)
        if value is not None:
            result[key] = value if key == "relative" else number(value)
    for point in geo.findall(".//mxPoint"):
        result["points"].append(
            {
                "as": point.get("as") or "point",
                "x": number(point.get("x")),
                "y": number(point.get("y")),
            }
        )
    return result


def plain_text(value: str | None) -> str:
    text = html.unescape(value or "")
    text = re.sub(r"<br\s*/?>", " / ", text)
    text = re.sub(r"<div[^>]*>", " / ", text)
    text = re.sub(r"</div>", " / ", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text).replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip(" /")


def font_size(style: str | None, value: str | None) -> float | None:
    for text in (value or "", style or ""):
        match = re.search(r"font-size:\s*(\d+(?:\.\d+)?)px", text)
        if match:
            return float(match.group(1))
    raw = style_value(style, "fontSize")
    return number(raw) if raw else None


def classify(style: str | None, value: str | None) -> str:
    style = style or ""
    tokens = style_map(style)
    if tokens.get("shape") == "parallelogram" or "parallelogramPerimeter" in style:
        return "io"
    base = style.split(";")[0]
    if base == "ellipse":
        return "start-end"
    if base == "rhombus" or tokens.get("shape") == "rhombus":
        return "decision"
    if base == "text":
        fill = tokens.get("fillColor")
        return "phase-label" if fill not in (None, "", "none", "default") else "branch-label"
    if tokens.get("rounded") == "1" or base in ("rounded", "rect", "rectangle"):
        return "process"
    return "other"


def iter_cells(model: ET.Element):
    graph_root = model.find("root")
    if graph_root is None:
        raise ValueError("mxGraphModel has no <root>")
    for child in graph_root:
        if child.tag == "UserObject":
            cells = child.findall("mxCell")
            if cells:
                yield child, cells[0]
        elif child.tag == "mxCell" and child.get("id") not in (None, "0", "1"):
            yield None, child


def collect(model: ET.Element) -> dict[str, list[dict[str, Any]]]:
    vertices: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    for wrapper, cell in iter_cells(model):
        cid = (wrapper.get("id") if wrapper is not None else cell.get("id")) or ""
        value = (wrapper.get("label") if wrapper is not None else None) or cell.get("value") or ""
        style = cell.get("style") or ""
        geo = geometry(cell)
        if cell.get("edge") == "1":
            edges.append(
                {
                    "id": cid,
                    "source": cell.get("source") or "",
                    "target": cell.get("target") or "",
                    "style": style,
                    "geometry": geo,
                    "label": plain_text(value),
                    "parent": cell.get("parent"),
                }
            )
        else:
            vertices.append(
                {
                    "id": cid,
                    "kind": classify(style, value),
                    "style": style,
                    "geometry": geo,
                    "font_size": font_size(style, value),
                    "text": plain_text(value),
                    "parent": cell.get("parent"),
                }
            )
    return {"vertices": vertices, "edges": edges}


def edge_route(style: str) -> str:
    tokens = style_map(style)
    keys = [key for key in ("exitX", "exitY", "entryX", "entryY") if key in tokens]
    if not keys:
        return "auto"
    return ",".join(f"{key}={tokens[key]}" for key in keys)


def print_inventory(
    path: Path,
    page_name: str,
    model: ET.Element,
    data: dict[str, list[dict[str, Any]]],
    as_json: bool,
) -> None:
    background = model.get("background") or "none"
    if as_json:
        payload = {
            "file": str(path),
            "page": page_name,
            "background": background,
            **data,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    vertices = data["vertices"]
    edges = data["edges"]
    print(
        f"File: {path} | page: {page_name} | background: {background} | "
        f"vertices: {len(vertices)} | edges: {len(edges)}"
    )

    counts = Counter(vertex["kind"] for vertex in vertices)
    print(
        "Counts: "
        + ", ".join(f"{kind}={counts.get(kind, 0)}" for kind in KIND_ORDER)
    )

    for kind in KIND_ORDER:
        group = [vertex for vertex in vertices if vertex["kind"] == kind]
        if not group:
            continue
        print(f"\n{kind.upper()} ({len(group)})")
        for vertex in group:
            geo = vertex["geometry"]
            size = f"{fmt_number(geo.get('width'))}x{fmt_number(geo.get('height'))}"
            pos = f"({fmt_number(geo.get('x'))},{fmt_number(geo.get('y'))})"
            fill = style_value(vertex["style"], "fillColor") or "default"
            stroke = style_value(vertex["style"], "strokeColor") or "default"
            font = fmt_number(vertex["font_size"]) + "px" if vertex["font_size"] else "default"
            text = vertex["text"][:80]
            print(
                f"  {vertex['id']} {size} @ {pos} fill={fill} stroke={stroke} "
                f"font={font} text={text!r}"
            )

    if edges:
        print(f"\nEDGES ({len(edges)})")
        for edge in edges:
            label = f" label={edge['label']!r}" if edge["label"] else ""
            print(
                f"  {edge['id']} {edge['source']} -> {edge['target']} "
                f"route={edge_route(edge['style'])}{label}"
            )
        print("\nEDGE STYLE SIGNATURES")
        for style, count in Counter(edge["style"] for edge in edges).most_common():
            print(f"  {count}x {style}")

    print("\nVERTEX STYLE SIGNATURES")
    for style, count in Counter(vertex["style"] for vertex in vertices).most_common():
        print(f"  {count}x {style}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="path to a .drawio file")
    parser.add_argument("--page", type=int, default=0, help="diagram page index (default 0)")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of a table")
    args = parser.parse_args(argv)

    try:
        model, page_name = load_model(args.file, args.page)
        data = collect(model)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print_inventory(args.file, page_name, model, data, args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())