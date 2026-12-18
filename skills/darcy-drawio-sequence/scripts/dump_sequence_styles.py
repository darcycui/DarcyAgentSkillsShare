#!/usr/bin/env python3
"""Inventory the sequence-diagram elements and styles in a .drawio file.

Usage:
    python3 dump_sequence_styles.py FILE.drawio [--json] [--page N]

Handles both uncompressed <mxGraphModel> files and draw.io's compressed
<diagram> payload (base64 + raw deflate + URL encoding).
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import urllib.parse
import zlib
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any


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

    xml_text = urllib.parse.unquote(xml_text)
    return ET.fromstring(xml_text)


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


def geometry(cell: ET.Element) -> dict[str, Any]:
    geo = cell.find("mxGeometry")
    if geo is None:
        return {"points": []}
    result: dict[str, Any] = {
        key: geo.get(key)
        for key in ("x", "y", "width", "height", "relative")
        if geo.get(key) is not None
    }
    points = []
    for point in geo.findall(".//mxPoint"):
        points.append(
            {
                "as": point.get("as") or "point",
                "x": point.get("x"),
                "y": point.get("y"),
            }
        )
    result["points"] = points
    return result


def number(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def int_if_whole(value: float | None) -> int | float | None:
    if value is None:
        return None
    return int(value) if value.is_integer() else value


def main_cell(user_object: ET.Element) -> ET.Element | None:
    cells = user_object.findall("mxCell")
    return cells[0] if cells else None


def child_cells(user_object: ET.Element) -> list[ET.Element]:
    return user_object.findall("mxCell")


def class_name(style: str | None) -> str:
    if not style:
        return "unknown"
    if "shape=umlLifeline" in style:
        return "actor" if "participant=seqActorStick" in style else "object"
    if "shape=umlFrame" in style:
        return "frame"
    if style_value(style, "edge") == "1" or "endArrow=" in style:
        return "edge"
    if style_value(style, "shape") == "line":
        return "line"
    if style.startswith("text") or "text;" in style:
        return "text"
    if "ellipse" in style:
        return "ellipse"
    return "shape"


def collect(model: ET.Element, path: Path, page_name: str) -> dict[str, Any]:
    graph_root = model.find("root")
    if graph_root is None:
        raise ValueError("mxGraphModel has no <root>")

    root_children = list(graph_root)
    user_objects = [child for child in root_children if child.tag == "UserObject"]
    direct_cells = [
        child
        for child in root_children
        if child.tag == "mxCell" and child.get("id") not in (None, "0", "1")
    ]

    participants: list[dict[str, Any]] = []
    activations: list[dict[str, Any]] = []
    messages: list[dict[str, Any]] = []
    fragments: list[dict[str, Any]] = []
    notes: list[dict[str, Any]] = []
    other_user_objects: list[dict[str, Any]] = []

    id_info: dict[str, str] = {}

    for user_object in user_objects:
        uid = user_object.get("id") or ""
        label = user_object.get("label") or ""
        cells = child_cells(user_object)
        if not cells:
            continue
        main = cells[0]
        style = main.get("style") or ""
        kind = class_name(style)

        if kind in {"actor", "object"}:
            geo = geometry(main)
            width = number(geo.get("width"))
            x = number(geo.get("x")) or 0
            entry = {
                "id": uid,
                "label": label or main.get("value") or "",
                "kind": kind,
                "x": int_if_whole(x),
                "y": int_if_whole(number(geo.get("y")) or 0),
                "width": int_if_whole(width),
                "height": int_if_whole(number(geo.get("height"))),
                "header_size": style_value(style, "size"),
                "lifeline_color": style_value(style, "lifelineColor"),
                "lifeline_dashed": style_value(style, "lifelineDashed"),
                "lifeline_mirror": style_value(style, "lifelineMirror"),
                "fill": style_value(style, "fillColor"),
                "stroke": style_value(style, "strokeColor"),
                "font": style_value(style, "fontFamily"),
                "font_size": style_value(style, "fontSize"),
                "style": style,
            }
            participants.append(entry)
            id_info[uid] = entry["label"]

            for activation_cell in cells[1:]:
                activation_style = activation_cell.get("style") or ""
                if "orthogonalPerimeter" not in activation_style and "umlLifeline" not in activation_style:
                    continue
                activation_geo = geometry(activation_cell)
                act_x = number(activation_geo.get("x")) or 0
                act_w = number(activation_geo.get("width")) or 0
                act_id = activation_cell.get("id") or ""
                abs_left = x + act_x
                activation = {
                    "id": act_id,
                    "participant": entry["label"],
                    "participant_id": uid,
                    "x": int_if_whole(act_x),
                    "y": int_if_whole(number(activation_geo.get("y")) or 0),
                    "width": int_if_whole(act_w),
                    "height": int_if_whole(number(activation_geo.get("height"))),
                    "abs_left": int_if_whole(abs_left),
                    "abs_right": int_if_whole(abs_left + act_w),
                    "fill": style_value(activation_style, "fillColor"),
                    "stroke": style_value(activation_style, "strokeColor"),
                    "style": activation_style,
                }
                activations.append(activation)
                id_info[act_id] = f"{entry['label']} [activation {act_id}]"

        elif kind == "edge":
            geo = geometry(main)
            source = main.get("source") or ""
            target = main.get("target") or ""
            dashed = style_value(style, "dashed") == "1"
            if source and source == target:
                message_kind = "self"
            elif dashed:
                message_kind = "dashed"
            else:
                message_kind = "solid"
            messages.append(
                {
                    "id": uid,
                    "label": label or main.get("value") or "",
                    "kind": message_kind,
                    "source": source,
                    "source_label": id_info.get(source, source),
                    "target": target,
                    "target_label": id_info.get(target, target),
                    "style": style,
                    "geometry": geo,
                }
            )
            id_info[uid] = label or f"edge-{uid}"

        elif kind == "frame":
            geo = geometry(main)
            fragments.append(
                {
                    "id": uid,
                    "label": label or main.get("value") or "",
                    "x": int_if_whole(number(geo.get("x"))),
                    "y": int_if_whole(number(geo.get("y"))),
                    "width": int_if_whole(number(geo.get("width"))),
                    "height": int_if_whole(number(geo.get("height"))),
                    "style": style,
                    "children": [],
                }
            )
            id_info[uid] = label or f"frame-{uid}"

        elif label:
            geo = geometry(main)
            notes.append(
                {
                    "id": uid,
                    "label": label,
                    "x": int_if_whole(number(geo.get("x"))),
                    "y": int_if_whole(number(geo.get("y"))),
                    "width": int_if_whole(number(geo.get("width"))),
                    "height": int_if_whole(number(geo.get("height"))),
                    "fill": style_value(style, "fillColor"),
                    "stroke": style_value(style, "strokeColor"),
                    "mermaid_id": user_object.get("mermaidId"),
                    "style": style,
                }
            )
        else:
            other_user_objects.append({"id": uid, "label": label, "style": style})

    participant_by_id = {participant["id"]: participant for participant in participants}
    activation_ids = {activation["id"] for activation in activations}
    frame_by_id = {frame["id"]: frame for frame in fragments}
    number_circles: list[dict[str, Any]] = []
    text_cells: list[dict[str, Any]] = []
    other_cells: list[dict[str, Any]] = []

    for cell in direct_cells:
        cid = cell.get("id") or ""
        parent = cell.get("parent") or ""
        style = cell.get("style") or ""
        geo = geometry(cell)
        value = cell.get("value") or ""
        is_activation = "orthogonalPerimeter" in style or "targetShapes=umlLifeline" in style
        if is_activation and parent in participant_by_id and cid not in activation_ids:
            participant = participant_by_id[parent]
            act_x = number(geo.get("x")) or 0
            act_w = number(geo.get("width")) or 0
            abs_left = (number(str(participant["x"])) or 0) + act_x
            activation = {
                "id": cid,
                "participant": participant["label"],
                "participant_id": parent,
                "x": int_if_whole(act_x),
                "y": int_if_whole(number(geo.get("y")) or 0),
                "width": int_if_whole(act_w),
                "height": int_if_whole(number(geo.get("height"))),
                "abs_left": int_if_whole(abs_left),
                "abs_right": int_if_whole(abs_left + act_w),
                "fill": style_value(style, "fillColor"),
                "stroke": style_value(style, "strokeColor"),
                "style": style,
            }
            activations.append(activation)
            activation_ids.add(cid)
            id_info[cid] = f"{participant['label']} [activation {cid}]"
            continue
        if parent in frame_by_id:
            frame_by_id[parent]["children"].append(
                {
                    "id": cid,
                    "value": value,
                    "kind": class_name(style),
                    "x": int_if_whole(number(geo.get("x"))),
                    "y": int_if_whole(number(geo.get("y"))),
                    "width": int_if_whole(number(geo.get("width"))),
                    "height": int_if_whole(number(geo.get("height"))),
                    "style": style,
                }
            )
        elif "ellipse" in style:
            number_circles.append(
                {
                    "id": cid,
                    "value": value,
                    "x": int_if_whole(number(geo.get("x"))),
                    "y": int_if_whole(number(geo.get("y"))),
                    "width": int_if_whole(number(geo.get("width"))),
                    "height": int_if_whole(number(geo.get("height"))),
                    "style": style,
                }
            )
        elif class_name(style) == "text" or value:
            text_cells.append(
                {
                    "id": cid,
                    "value": value,
                    "x": int_if_whole(number(geo.get("x"))),
                    "y": int_if_whole(number(geo.get("y"))),
                    "width": int_if_whole(number(geo.get("width"))),
                    "height": int_if_whole(number(geo.get("height"))),
                    "style": style,
                }
            )
        else:
            other_cells.append({"id": cid, "value": value, "style": style})

    # Resolve message endpoints now that all participant/activation ids are known.
    for message in messages:
        message["source_label"] = id_info.get(message["source"], message["source"])
        message["target_label"] = id_info.get(message["target"], message["target"])

    return {
        "file": str(path),
        "page": page_name,
        "participants": participants,
        "activations": activations,
        "messages": messages,
        "fragments": fragments,
        "number_circles": number_circles,
        "notes": notes,
        "text_cells": text_cells,
        "other_user_objects": other_user_objects,
        "other_cells": other_cells,
    }


def print_human(data: dict[str, Any]) -> None:
    print(f"file: {data['file']}")
    print(f"page: {data['page']}")
    print(
        "counts:"
        f" participants={len(data['participants'])}"
        f" activations={len(data['activations'])}"
        f" messages={len(data['messages'])}"
        f" frames={len(data['fragments'])}"
        f" numbers={len(data['number_circles'])}"
        f" notes={len(data['notes'])}"
        f" text_cells={len(data['text_cells'])}"
    )

    print("\nPARTICIPANTS")
    for p in data["participants"]:
        print(
            f"- [{p['label']}] id={p['id']} kind={p['kind']}"
            f" x={p['x']} y={p['y']} w={p['width']} h={p['height']}"
            f" header={p['header_size']} fill={p['fill']} stroke={p['stroke']}"
            f" lifeline={p['lifeline_color']} mirror={p['lifeline_mirror']}"
        )
        print(f"  style={p['style']}")

    print("\nACTIVATIONS")
    for a in data["activations"]:
        print(
            f"- id={a['id']} participant=[{a['participant']}]"
            f" x={a['x']} y={a['y']} w={a['width']} h={a['height']}"
            f" abs={a['abs_left']}..{a['abs_right']}"
            f" fill={a['fill']} stroke={a['stroke']}"
        )

    print("\nMESSAGES")
    for m in data["messages"]:
        print(
            f"- #{m['id']} [{m['label']}] {m['kind']}"
            f" {m['source_label']} -> {m['target_label']}"
        )
        print(f"  points={m['geometry']['points']}")
        print(f"  style={m['style']}")

    print("\nFRAGMENTS")
    for f in data["fragments"]:
        print(
            f"- [{f['label']}] id={f['id']} x={f['x']} y={f['y']}"
            f" w={f['width']} h={f['height']}"
        )
        print(f"  style={f['style']}")
        for child in f["children"]:
            print(
                f"  child id={child['id']} kind={child['kind']}"
                f" value={child['value']!r} x={child['x']} y={child['y']}"
                f" w={child['width']} h={child['height']}"
            )

    print("\nNUMBER CIRCLES")
    for c in data["number_circles"]:
        print(
            f"- {c['value']} id={c['id']} x={c['x']} y={c['y']}"
            f" w={c['width']} h={c['height']}"
        )

    print("\nNOTES / CALLOUTS")
    for n in data["notes"]:
        print(
            f"- [{n['label']}] id={n['id']} x={n['x']} y={n['y']}"
            f" w={n['width']} h={n['height']} fill={n['fill']} stroke={n['stroke']}"
        )

    print("\nTEXT CELLS")
    for t in data["text_cells"]:
        print(
            f"- {t['value']!r} id={t['id']} x={t['x']} y={t['y']}"
            f" w={t['width']} h={t['height']}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help=".drawio file")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text")
    parser.add_argument("--page", type=int, default=0, help="0-based page index")
    args = parser.parse_args()

    try:
        model, page_name = load_model(args.file, args.page)
        data = collect(model, args.file, page_name)
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print_human(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
