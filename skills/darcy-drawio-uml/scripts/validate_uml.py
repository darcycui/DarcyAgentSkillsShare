#!/usr/bin/env python3
"""Validate a draw.io UML class diagram against the darcy-drawio-uml style.

Usage:
    python3 validate_uml.py <file.drawio> [--strict]

Checks the white background, class/interface swimlanes, 26 px rows with 16 px
text, 8 px dividers, palettes, the seven relationship signatures, and edge
endpoints. Exits 1 when an error is found. --strict also rejects the optional
green/purple category colors and nonstandard headers.
"""

import argparse
import base64
import html
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
import zlib

CLASS_FILL = "#dae8fc"
CLASS_STROKE = "#6c8ebf"
IFACE_FILLS = {"#ffe6cc", "#fff2cc"}
IFACE_STROKES = {"#d79b00", "#d6b656"}
HIGHLIGHT_FILLS = {"#f8cecc", "#ffcccc", "#dae8fc"}
CATEGORY_FILLS = {"#d5e8d4", "#e1d5e7"}
ALLOWED_WIDTHS = {"360", "380", "400", "480"}
RELATIONS = {
    "extends",
    "implementation",
    "aggregation",
    "composition",
    "association",
    "use",
    "inner_class",
}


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
            model = ET.fromstring(decode_diagram(text))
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


def has_16px(value, style):
    if re.search(r"font-size:\s*16px", value or ""):
        return True
    return style_dict(style).get("fontSize") == "16"


def geom(cell):
    g = cell.find("mxGeometry")
    def num(key):
        try:
            return float(g.get(key)) if g is not None and g.get(key) else None
        except ValueError:
            return None
    return {
        "x": num("x"),
        "y": num("y"),
        "width": num("width"),
        "height": num("height"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    parser.add_argument("--strict", action="store_true", help="reject category colors and nonstandard headers")
    args = parser.parse_args()

    try:
        models = load_models(args.file)
    except Exception as exc:
        print(f"ERROR: cannot parse {args.file}: {exc}")
        return 2

    errors = []
    warnings = []
    stats = {"classes": 0, "interfaces": 0, "rows": 0, "dividers": 0, "edges": 0}

    for name, model in models:
        label = f"[{name}]"
        if (model.get("background") or "").lower() != "#ffffff":
            errors.append(f'{label} mxGraphModel must set background="#ffffff"')

        cells = {}
        for cell in model.iter("mxCell"):
            cid = cell.get("id")
            if not cid:
                errors.append(f"{label} cell without id")
                continue
            if cid in cells:
                errors.append(f"{label} duplicate id {cid}")
            cells[cid] = cell

        containers = [c for c in cells.values() if (c.get("style") or "").split(";", 1)[0] == "swimlane"]
        dividers = [c for c in cells.values() if (c.get("style") or "").split(";", 1)[0] == "line"]
        rows = [
            c
            for c in cells.values()
            if c.get("vertex") == "1"
            and c.get("parent") in {x.get("id") for x in containers}
            and (c.get("style") or "").split(";", 1)[0] != "line"
        ]
        edges = [c for c in cells.values() if c.get("edge") == "1"]

        stats["classes"] += sum(1 for c in containers if "<<Interface>>" not in plain(c.get("value")))
        stats["interfaces"] += sum(1 for c in containers if "<<Interface>>" in plain(c.get("value")))
        stats["rows"] += len(rows)
        stats["dividers"] += len(dividers)
        stats["edges"] += len(edges)

        for cell in containers:
            cid = cell.get("id")
            s = style_dict(cell.get("style"))
            title = plain(cell.get("value"))
            is_iface = "<<Interface>>" in title
            g = geom(cell)
            kind = "interface" if is_iface else "class"

            if is_iface:
                if s.get("startSize") != "40":
                    errors.append(f"{label} {cid} interface header must use startSize=40 (got {s.get('startSize')})")
                if s.get("fillColor") not in IFACE_FILLS:
                    errors.append(f"{label} {cid} interface fill must be #ffe6cc or #fff2cc (got {s.get('fillColor')})")
                if s.get("strokeColor") not in IFACE_STROKES:
                    errors.append(f"{label} {cid} interface stroke must be #d79b00 or #d6b656 (got {s.get('strokeColor')})")
            else:
                if s.get("startSize") != "26":
                    msg = f"{label} {cid} class header should use startSize=26 (got {s.get('startSize')})"
                    (errors if args.strict else warnings).append(msg)
                if s.get("fillColor") == CLASS_FILL:
                    if s.get("strokeColor") != CLASS_STROKE:
                        errors.append(f"{label} {cid} default class stroke must be {CLASS_STROKE}")
                elif s.get("fillColor") in CATEGORY_FILLS:
                    msg = f"{label} {cid} uses optional category color {s.get('fillColor')}"
                    (errors if args.strict else warnings).append(msg)
                else:
                    errors.append(f"{label} {cid} class fill must be {CLASS_FILL} (got {s.get('fillColor')})")

            if g["width"] is not None and str(int(g["width"])) not in ALLOWED_WIDTHS:
                warnings.append(f"{label} {cid} width {int(g['width'])} is outside 360/380/400/480")

            child_rows = [r for r in rows if r.get("parent") == cid]
            child_dividers = [d for d in dividers if d.get("parent") == cid]
            div_y = geom(child_dividers[0])["y"] if child_dividers else None
            if not is_iface:
                attrs = 0
                if div_y is not None:
                    attrs = sum(1 for r in child_rows if (geom(r)["y"] or 0) < div_y)
                methods = len(child_rows) - attrs
                expected = 26 + 26 * attrs + (8 if div_y is not None else 0) + 26 * methods
            else:
                if child_dividers:
                    errors.append(f"{label} {cid} interface must not contain a divider")
                expected = 40 + 26 * len(child_rows)
            if g["height"] is not None and abs(g["height"] - expected) > 1:
                msg = f"{label} {cid} height {int(g['height'])} != expected {expected}"
                (errors if args.strict else warnings).append(msg)

        for cell in rows:
            cid = cell.get("id")
            s = style_dict(cell.get("style"))
            g = geom(cell)
            if g["height"] is None or abs(g["height"] - 26) > 0.5:
                errors.append(f"{label} {cid} row height must be 26 (got {g['height']})")
            if not has_16px(cell.get("value"), cell.get("style")):
                errors.append(f"{label} {cid} row text must be 16 px")
            if s.get("html") != "1":
                warnings.append(f"{label} {cid} row should set html=1")
            if s.get("align") != "left":
                warnings.append(f"{label} {cid} row should use align=left")
            fill = s.get("fillColor")
            if fill and fill != "none" and fill not in HIGHLIGHT_FILLS:
                msg = f"{label} {cid} row fill {fill} is not a highlight color"
                (errors if args.strict else warnings).append(msg)

        for cell in dividers:
            cid = cell.get("id")
            s = style_dict(cell.get("style"))
            g = geom(cell)
            if g["height"] is None or abs(g["height"] - 8) > 0.5:
                errors.append(f"{label} {cid} divider height must be 8 (got {g['height']})")
            if s.get("strokeColor") != "inherit":
                errors.append(f"{label} {cid} divider must use strokeColor=inherit")

        for cell in edges:
            cid = cell.get("id")
            s = style_dict(cell.get("style"))
            kind = relation_kind(cell.get("style"))
            src, tgt = cell.get("source"), cell.get("target")
            if kind not in RELATIONS:
                errors.append(f"{label} {cid} edge has no recognized UML arrow signature")
            if src and src not in cells:
                errors.append(f"{label} {cid} source {src} does not exist")
            if tgt and tgt not in cells:
                errors.append(f"{label} {cid} target {tgt} does not exist")
            if not src and not tgt:
                g = cell.find("mxGeometry")
                has_points = g is not None and (
                    g.find('mxPoint[@as="sourcePoint"]') is not None
                    or g.find('mxPoint[@as="targetPoint"]') is not None
                )
                if not has_points:
                    warnings.append(f"{label} {cid} edge has no endpoints and no absolute points")
            elif (
                kind not in ("other", "inner_class")
                and s.get("edgeStyle") != "orthogonalEdgeStyle"
            ):
                msg = f"{label} {cid} diagram edge should use orthogonalEdgeStyle"
                (errors if args.strict else warnings).append(msg)
            if plain(cell.get("value")) and s.get("fontSize") not in (None, "11"):
                warnings.append(f"{label} {cid} relation label should use fontSize=11")

    for message in errors:
        print(f"ERROR: {message}")
    for message in warnings:
        print(f"WARN: {message}")

    total_errors = len(errors)
    if total_errors:
        print(
            f"FAILED: {total_errors} error(s), {len(warnings)} warning(s) | "
            f"{stats['classes']} classes, {stats['interfaces']} interfaces, "
            f"{stats['rows']} rows, {stats['dividers']} dividers, {stats['edges']} edges"
        )
        return 1
    print(
        f"OK: {stats['classes']} classes, {stats['interfaces']} interfaces, "
        f"{stats['rows']} rows, {stats['dividers']} dividers, {stats['edges']} edges "
        f"({len(warnings)} warning(s))"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
