#!/usr/bin/env python3
"""Inventory the layered-architecture elements and styles in a .drawio file.

Usage:
    python3 dump_architecture_styles.py FILE.drawio [--json] [--page N]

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
    "title",
    "subtitle",
    "layer-band",
    "component",
    "nested-container",
    "third-party",
    "cloud-platform",
    "feedback-label",
    "legend",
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


def classify(
    style: str | None,
    geo: dict[str, Any],
    parent: str | None,
    band_ids: set[str],
) -> str:
    tokens = style_map(style)
    base = (style or "").split(";")[0]

    if base == "swimlane" and tokens.get("startSize") == "36":
        return "layer-band"
    if base == "swimlane" and tokens.get("startSize") == "26":
        return "nested-container"
    if base == "text":
        if tokens.get("fontColor") == "#78909c":
            return "subtitle"
        if tokens.get("fillColor") == "#f8cecc":
            return "feedback-label"
        if tokens.get("fontColor") == "#90a4ae":
            return "legend"
        if number(tokens.get("fontSize")) == 26:
            return "title"
        return "other"
    if base == "ellipse":
        return "third-party"
    if tokens.get("shape") == "cloud":
        return "cloud-platform"
    if (
        tokens.get("rounded") == "1"
        and tokens.get("fillColor") == "#ffffff"
        and parent in band_ids
        and geometry_height_is_card(geo)
    ):
        return "component"
    return "other"


def geometry_height_is_card(geo: dict[str, Any]) -> bool:
    height = geo.get("height")
    return height is not None and abs(float(height) - 52) <= 0.01


def collect(model: ET.Element) -> dict[str, list[dict[str, Any]]]:
    raw_vertices: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    for wrapper, cell in iter_cells(model):
        cid = (wrapper.get("id") if wrapper is not None else cell.get("id")) or ""
        value = (wrapper.get("label") if wrapper is not None else None) or cell.get("value") or ""
        style = cell.get("style") or ""
        geo = geometry(cell)
        parent = cell.get("parent")
        if cell.get("edge") == "1":
            tokens = style_map(style)
            edges.append(
                {
                    "id": cid,
                    "source": cell.get("source") or "",
                    "target": cell.get("target") or "",
                    "style": style,
                    "geometry": geo,
                    "label": plain_text(value),
                    "parent": parent,
                    "dashed": tokens.get("dashed") == "1",
                    "stroke": tokens.get("strokeColor") or "",
                    "points": [p for p in geo.get("points", []) if p.get("as") == "point"],
                }
            )
        else:
            raw_vertices.append(
                {
                    "id": cid,
                    "style": style,
                    "geometry": geo,
                    "font_size": font_size(style, value),
                    "text": plain_text(value),
                    "value": value,
                    "parent": parent,
                }
            )

    band_ids = {
        vertex["id"]
        for vertex in raw_vertices
        if classify(vertex["style"], vertex["geometry"], vertex["parent"], set()) == "layer-band"
    }

    vertices: list[dict[str, Any]] = []
    for vertex in raw_vertices:
        vertex["kind"] = classify(vertex["style"], vertex["geometry"], vertex["parent"], band_ids)
        vertices.append(vertex)

    return {"vertices": vertices, "edges": edges}


def edge_route(style: str) -> str:
    tokens = style_map(style)
    keys = [key for key in ("exitX", "exitY", "entryX", "entryY") if key in tokens]
    if not keys:
        return "auto"
    return ",".join(f"{key}={tokens[key]}" for key in keys)


def sorted_bands(vertices: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        (v for v in vertices if v["kind"] == "layer-band"),
        key=lambda v: v["geometry"].get("y") or 0,
    )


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
            "model": {
                "pageWidth": model.get("pageWidth"),
                "pageHeight": model.get("pageHeight"),
                "pageScale": model.get("pageScale"),
                "grid": model.get("grid"),
                "page": model.get("page"),
                "shadow": model.get("shadow"),
            },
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
    print("Counts: " + ", ".join(f"{kind}={counts.get(kind, 0)}" for kind in KIND_ORDER))

    bands = sorted_bands(vertices)
    if bands:
        print(f"\nLAYER BANDS ({len(bands)})")
        for band in bands:
            geo = band["geometry"]
            title = band["text"]
            children = [v for v in vertices if v["parent"] == band["id"] and v["kind"] == "component"]
            fill = style_value(band["style"], "fillColor") or "default"
            stroke = style_value(band["style"], "strokeColor") or "default"
            print(
                f"  {band['id']} {fmt_number(geo.get('width'))}x{fmt_number(geo.get('height'))} "
                f"@ ({fmt_number(geo.get('x'))},{fmt_number(geo.get('y'))}) "
                f"fill={fill} stroke={stroke} components={len(children)} title={title!r}"
            )
            for child in sorted(children, key=lambda v: v["geometry"].get("x") or 0):
                cgeo = child["geometry"]
                stroke = style_value(child["style"], "strokeColor") or "default"
                font = fmt_number(child["font_size"]) + "px" if child["font_size"] else "default"
                print(
                    f"    {child['id']} {fmt_number(cgeo.get('width'))}x{fmt_number(cgeo.get('height'))} "
                    f"@ ({fmt_number(cgeo.get('x'))},{fmt_number(cgeo.get('y'))}) "
                    f"stroke={stroke} font={font} text={child['text'][:90]!r}"
                )

    text_kinds = [kind for kind in KIND_ORDER if kind not in ("layer-band", "component")]
    remaining = [v for v in vertices if v["kind"] in text_kinds]
    if remaining:
        print(f"\nOTHER VERTICES ({len(remaining)})")
        for vertex in remaining:
            geo = vertex["geometry"]
            fill = style_value(vertex["style"], "fillColor") or "none"
            stroke = style_value(vertex["style"], "strokeColor") or "none"
            font_color = style_value(vertex["style"], "fontColor") or "default"
            font = fmt_number(vertex["font_size"]) + "px" if vertex["font_size"] else "default"
            print(
                f"  {vertex['id']} [{vertex['kind']}] "
                f"{fmt_number(geo.get('width'))}x{fmt_number(geo.get('height'))} "
                f"@ ({fmt_number(geo.get('x'))},{fmt_number(geo.get('y'))}) "
                f"fill={fill} stroke={stroke} font={font} fontColor={font_color} "
                f"text={vertex['text'][:90]!r}"
            )

    if edges:
        print(f"\nEDGES ({len(edges)})")
        for edge in edges:
            label = f" label={edge['label']!r}" if edge["label"] else ""
            dashed = " dashed" if edge["dashed"] else ""
            points = " ".join(
                f"({fmt_number(p.get('x'))},{fmt_number(p.get('y'))})" for p in edge["points"]
            )
            route = f"{edge_route(edge['style'])} points={points}" if points else edge_route(edge["style"])
            print(
                f"  {edge['id']} {edge['source']} -> {edge['target']} "
                f"stroke={edge['stroke'] or 'default'}{dashed} route={route}{label}"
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