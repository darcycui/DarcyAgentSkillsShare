#!/usr/bin/env python3
"""Inventory a draw.io UML class diagram.

Usage:
    python3 dump_uml_styles.py <file.drawio> [--json]

Prints classes, interfaces, rows, dividers, highlighted rows, relationships,
style signatures, fonts, and sizes. Supports uncompressed and compressed
draw.io diagrams.
"""

import argparse
import base64
import html
import json
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
import zlib
from collections import Counter


CLASS_FILL = "#dae8fc"
CLASS_STROKE = "#6c8ebf"
IFACE_FILLS = {"#ffe6cc", "#fff2cc"}
IFACE_STROKES = {"#d79b00", "#d6b656"}
HIGHLIGHT_FILLS = {"#f8cecc", "#ffcccc", "#dae8fc"}
CATEGORY_FILLS = {"#d5e8d4", "#e1d5e7"}


def decode_diagram(text):
    data = base64.b64decode(text)
    data = zlib.decompress(data, -15)
    return urllib.parse.unquote(data.decode("utf-8"))


def load_models(path):
    root = ET.parse(path).getroot()
    models = []
    if root.tag == "mxGraphModel":
        models.append(("diagram", root))
        return models
    for diagram in root.findall("diagram"):
        name = diagram.get("name") or diagram.get("id") or "diagram"
        model = diagram.find("mxGraphModel")
        if model is None:
            text = (diagram.text or "").strip()
            if not text:
                continue
            try:
                model = ET.fromstring(decode_diagram(text))
            except Exception:
                continue
        models.append((name, model))
    return models


def style_dict(style):
    out = {}
    for part in (style or "").split(";"):
        if not part:
            continue
        if "=" in part:
            key, value = part.split("=", 1)
            out[key] = value
        else:
            out[part] = ""
    return out


def plain(value):
    if not value:
        return ""
    text = re.sub(r"<br\s*/?>", " ", value)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text).replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


def relation_kind(style):
    s = style_dict(style)
    arrow = s.get("endArrow", "")
    if s.get("startArrow") == "circlePlus":
        return "inner_class"
    if arrow == "diamondThin":
        return "composition" if s.get("endFill") == "1" else "aggregation"
    if arrow == "block":
        return "implementation" if s.get("dashed") == "1" else "extends"
    if arrow == "open":
        return "use" if s.get("dashed") == "1" else "association"
    return "other"


def font_sizes(value, style):
    sizes = set(re.findall(r"font-size:\s*(\d+(?:\.\d+)?)px", value or ""))
    s = style_dict(style)
    if "fontSize" in s:
        sizes.add(s["fontSize"])
    return sizes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()

    result = {"file": args.file, "diagrams": []}
    try:
        models = load_models(args.file)
    except Exception as exc:
        print(f"ERROR: cannot parse {args.file}: {exc}", file=sys.stderr)
        return 2

    for name, model in models:
        cells = {}
        duplicates = []
        for cell in model.iter("mxCell"):
            cid = cell.get("id")
            if cid in cells:
                duplicates.append(cid)
            cells[cid] = cell

        containers = []
        rows = []
        dividers = []
        edges = []
        legends = []
        for cell in model.iter("mxCell"):
            style = cell.get("style") or ""
            s = style_dict(style)
            if cell.get("edge") == "1":
                if cell.get("source") or cell.get("target"):
                    edges.append(cell)
                else:
                    legends.append(cell)
                continue
            if cell.get("vertex") != "1":
                continue
            first = style.split(";", 1)[0]
            if first == "swimlane":
                containers.append(cell)
            elif first == "line":
                dividers.append(cell)
            elif "text" in style:
                rows.append(cell)

        parent_ids = {c.get("id") for c in containers}
        container_info = []
        relation_counts = Counter()
        row_fonts = Counter()
        row_heights = Counter()

        for cell in containers:
            cid = cell.get("id")
            s = style_dict(cell.get("style"))
            geo = cell.find("mxGeometry")
            width = geo.get("width") if geo is not None else None
            height = geo.get("height") if geo is not None else None
            title = plain(cell.get("value"))
            children = [r for r in rows if r.get("parent") == cid]
            divs = [d for d in dividers if d.get("parent") == cid]
            div_y = None
            if divs:
                dg = divs[0].find("mxGeometry")
                div_y = float(dg.get("y")) if dg is not None and dg.get("y") else None
            attrs = 0
            methods = len(children)
            if div_y is not None:
                attrs = 0
                for row in children:
                    rg = row.find("mxGeometry")
                    ry = float(rg.get("y")) if rg is not None and rg.get("y") else 0.0
                    if ry < div_y:
                        attrs += 1
                methods = len(children) - attrs
            is_iface = "<<Interface>>" in title
            for row in children:
                rg = row.find("mxGeometry")
                if rg is not None and rg.get("height"):
                    row_heights[rg.get("height")] += 1
                for size in font_sizes(row.get("value"), row.get("style")):
                    if size.endswith("px"):
                        size = size[:-2]
                    row_fonts[size] += 1
            info = {
                "id": cid,
                "kind": "interface" if is_iface else "class",
                "title": title,
                "nested": s.get("fillColor") in IFACE_FILLS - {"#ffe6cc"},
                "width": width,
                "height": height,
                "startSize": s.get("startSize"),
                "fill": s.get("fillColor"),
                "stroke": s.get("strokeColor"),
                "attributes": attrs,
                "methods": methods,
                "divider": div_y is not None,
                "highlighted": sum(
                    1 for r in children if style_dict(r.get("style")).get("fillColor") in HIGHLIGHT_FILLS
                ),
            }
            container_info.append(info)

        edge_info = []
        for cell in edges + legends:
            s = style_dict(cell.get("style"))
            kind = relation_kind(cell.get("style"))
            relation_counts[kind] += 1
            src, tgt = cell.get("source"), cell.get("target")
            edge_info.append(
                {
                    "id": cell.get("id"),
                    "kind": kind,
                    "source": src,
                    "target": tgt,
                    "legend": not (src or tgt),
                    "label": plain(cell.get("value")),
                    "dashed": s.get("dashed") == "1",
                    "endArrow": s.get("endArrow"),
                    "endFill": s.get("endFill"),
                    "startArrow": s.get("startArrow"),
                    "orthogonal": s.get("edgeStyle") == "orthogonalEdgeStyle",
                    "fontSize": s.get("fontSize"),
                }
            )

        warnings = []
        if (model.get("background") or "").lower() != "#ffffff":
            warnings.append('missing background="#ffffff" on mxGraphModel')
        if duplicates:
            warnings.append(f"duplicate ids: {sorted(set(duplicates))}")
        for info in container_info:
            if info["kind"] == "class" and info["startSize"] != "26":
                warnings.append(f"class {info['title']} startSize={info['startSize']} (expected 26)")
            if info["kind"] == "interface" and info["startSize"] != "40":
                warnings.append(f"interface {info['title']} startSize={info['startSize']} (expected 40)")
            if info["kind"] == "class" and info["fill"] in CATEGORY_FILLS:
                warnings.append(f"class {info['title']} uses category color {info['fill']}")
        for edge in edge_info:
            if edge["kind"] == "other":
                warnings.append(f"edge {edge['id']} has no recognized UML arrow signature")
            if not edge["legend"] and not edge["orthogonal"]:
                warnings.append(f"edge {edge['id']} is not orthogonal")

        result["diagrams"].append(
            {
                "name": name,
                "model": {
                    "background": model.get("background"),
                    "pageWidth": model.get("pageWidth"),
                    "pageHeight": model.get("pageHeight"),
                    "gridSize": model.get("gridSize"),
                },
                "containers": container_info,
                "counts": {
                    "classes": sum(1 for c in container_info if c["kind"] == "class"),
                    "interfaces": sum(1 for c in container_info if c["kind"] == "interface"),
                    "rows": len(rows),
                    "dividers": len(dividers),
                    "edges": len(edges),
                    "legendEdges": len(legends),
                },
                "rowHeights": dict(row_heights),
                "rowFonts": dict(row_fonts),
                "relations": dict(relation_counts),
                "edges": edge_info,
                "warnings": warnings,
            }
        )

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    for d in result["diagrams"]:
        model = d["model"]
        print(f"FILE: {result['file']}")
        print(
            f"DIAGRAM: {d['name']}  page={model['pageWidth']}x{model['pageHeight']} "
            f"grid={model['gridSize']} background={model['background']}"
        )
        c = d["counts"]
        print(
            f"CONTAINERS: {c['classes']} classes, {c['interfaces']} interfaces | "
            f"rows={c['rows']} dividers={c['dividers']} edges={c['edges']} "
            f"legendEdges={c['legendEdges']}"
        )
        for info in d["containers"]:
            kind = "interface" if info["kind"] == "interface" else "class"
            nested = " nested" if info["nested"] else ""
            members = (
                f"members={info['methods']}"
                if info["kind"] == "interface"
                else f"attrs={info['attributes']} methods={info['methods']} divider={info['divider']}"
            )
            print(
                f"  [{kind}{nested}] {info['title']}  {info['width']}x{info['height']} "
                f"startSize={info['startSize']} {info['fill']}/{info['stroke']} {members}"
                + (f" highlighted={info['highlighted']}" if info["highlighted"] else "")
            )
        print(f"ROW HEIGHTS: {d['rowHeights']}  FONTS: {d['rowFonts']}")
        print(f"RELATIONS: {d['relations']}")
        for edge in d["edges"]:
            src = edge["source"] or "(abs)"
            tgt = edge["target"] or "(abs)"
            extra = " legend" if edge["legend"] else ""
            print(f"  {edge['kind']:<14} {src} -> {tgt}{extra}")
        if d["warnings"]:
            print("WARNINGS:")
            for warning in d["warnings"]:
                print(f"  - {warning}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
