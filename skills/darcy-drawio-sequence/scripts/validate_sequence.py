#!/usr/bin/env python3
"""Validate the structural and style invariants of a draw.io sequence diagram.

Usage:
    python3 validate_sequence.py FILE.drawio [--page N] [--strict]

Exit codes: 0 = no errors, 1 = errors (or warnings with --strict), 2 = parse error.
"""

from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from dump_sequence_styles import collect, load_model, style_value

TOLERANCE = 2.0


def approx(a: float | None, b: float | None, tolerance: float = TOLERANCE) -> bool:
    return a is not None and b is not None and abs(a - b) <= tolerance


def as_number(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def text_width(label: str, font_size: float = 16.0) -> float:
    width = 0.0
    for char in label:
        code = ord(char)
        if 0x4E00 <= code <= 0x9FFF or 0x3400 <= code <= 0x4DBF:
            width += font_size
        elif char in "()[]{}<>#_./:+-":
            width += font_size * 0.45
        elif code < 128:
            width += font_size * 0.5
        else:
            width += font_size * 0.7
    return width


def find_endpoint(
    endpoint_id: str,
    participants: dict[str, dict[str, Any]],
    activations: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    if endpoint_id in participants:
        return {"type": "participant", **participants[endpoint_id]}
    if endpoint_id in activations:
        return {"type": "activation", **activations[endpoint_id]}
    return None


def endpoint_center(endpoint: dict[str, Any]) -> float:
    if endpoint["type"] == "activation":
        return (endpoint["abs_left"] + endpoint["abs_right"]) / 2
    return endpoint["x"] + endpoint["width"] / 2


def validate(data: dict[str, Any], model: ET.Element, strict: bool) -> int:
    errors: list[str] = []
    warnings: list[str] = []

    def error(message: str) -> None:
        errors.append(message)

    def warn(message: str) -> None:
        warnings.append(message)

    graph_root = model.find("root")
    if graph_root is None:
        error("mxGraphModel has no <root>")
        return finish(data, errors, warnings, strict)

    root_ids = [child.get("id") for child in graph_root]
    if "0" not in root_ids or "1" not in root_ids:
        error("root layer cells id=0 and id=1 must exist")

    seen_ids: set[str] = set()
    duplicate_ids: set[str] = set()
    for element in graph_root.iter():
        cid = element.get("id")
        if not cid:
            continue
        if cid in seen_ids:
            duplicate_ids.add(cid)
        seen_ids.add(cid)
    for cid in sorted(duplicate_ids):
        error(f"duplicate cell id: {cid}")

    participants = {p["id"]: p for p in data["participants"]}
    activations = {a["id"]: a for a in data["activations"]}
    messages = data["messages"]
    frames = data["fragments"]
    circles = data["number_circles"]
    notes = data["notes"]
    text_cells = data["text_cells"]

    # --- participants -----------------------------------------------------
    if not participants:
        error("no participants (shape=umlLifeline) found")
    for p in data["participants"]:
        style = p["style"]
        label = p["label"]
        width = as_number(p["width"]) or 0
        height = as_number(p["height"]) or 0
        if "shape=umlLifeline" not in style:
            error(f"participant [{label}] is not shape=umlLifeline")
        if "container=1" not in style:
            error(f"participant [{label}] must have container=1")
        if style_value(style, "lifelineMirror") != "1":
            error(f"participant [{label}] must have lifelineMirror=1")
        if not style_value(style, "lifelineColor"):
            error(f"participant [{label}] must have lifelineColor")
        if style_value(style, "lifelineDashed") not in ("0", ""):
            warn(f"participant [{label}] lifelineDashed={style_value(style, 'lifelineDashed')} (expected 0)")
        if width < 20 or height <= 0:
            error(f"participant [{label}] has invalid size {width}x{height}")

        if p["kind"] == "actor":
            if "participant=seqActorStick" not in style:
                error(f"actor [{label}] must use participant=seqActorStick")
            if style_value(style, "size") != "90":
                error(f"actor [{label}] must use size=90")
            if abs(width - 150) > 1:
                warn(f"actor [{label}] width={width:g}; example uses 150")
            if style_value(style, "fillColor") != "#ffe6cc":
                warn(f"actor [{label}] fillColor={style_value(style, 'fillColor')} (example #ffe6cc)")
            if style_value(style, "strokeColor") != "#d79b00":
                warn(f"actor [{label}] strokeColor={style_value(style, 'strokeColor')} (example #d79b00)")
        else:
            if style_value(style, "size") != "65":
                error(f"object [{label}] must use size=65")
            if style_value(style, "strokeColor") == "default":
                warn(f"object [{label}] uses strokeColor=default; canonicalize to #666666")
            if style_value(style, "gradientColor"):
                warn(f"object [{label}] has gradientColor; example uses no gradient")
            if style_value(style, "fillColor") != "#f5f5f5":
                warn(f"object [{label}] fillColor={style_value(style, 'fillColor')} (example #f5f5f5)")

        estimated_padding = (width - text_width(label)) / 2
        if estimated_padding < 5:
            warn(
                f"participant [{label}] estimated horizontal padding "
                f"{estimated_padding:.1f}px < 5px; visual 10px check required"
            )

    # --- activations ------------------------------------------------------
    if not activations:
        warn("no activation cells found")
    for a in data["activations"]:
        style = a["style"]
        width = as_number(a["width"]) or 0
        height = as_number(a["height"]) or 0
        participant = participants.get(a["participant_id"])
        if participant is None:
            error(f"activation {a['id']} references unknown participant {a['participant_id']}")
            continue
        if abs(width - 10) > 0.1:
            error(f"activation {a['id']} width={width:g} (expected 10)")
        if height <= 0:
            error(f"activation {a['id']} has non-positive height")
        if "perimeter=orthogonalPerimeter" not in style:
            error(f"activation {a['id']} must use perimeter=orthogonalPerimeter")
        if "targetShapes=umlLifeline" not in style:
            error(f"activation {a['id']} must use targetShapes=umlLifeline")
        if "outlineConnect=0" not in style:
            warn(f"activation {a['id']} missing outlineConnect=0")
        if "portConstraint=eastwest" not in style:
            warn(f"activation {a['id']} missing portConstraint=eastwest")
        expected_x = (as_number(participant["width"]) or 0) / 2 - 5
        if not approx(as_number(a["x"]), expected_x, 1.5):
            error(
                f"activation {a['id']} x={a['x']} (expected ~{expected_x:.1f} "
                f"for participant width {participant['width']})"
            )
        fill = style_value(style, "fillColor")
        stroke = style_value(style, "strokeColor")
        if (fill, stroke) == ("#fff2cc", "#d6b656"):
            pass
        elif (fill, stroke) == ("#b85450", "#b85450"):
            warn(f"activation {a['id']} uses the red #b85450 variant")
        else:
            error(f"activation {a['id']} colors fill={fill} stroke={stroke} (expected #fff2cc/#d6b656)")

    # --- messages ---------------------------------------------------------
    if not messages:
        error("no message edges found")
    for m in messages:
        style = m["style"]
        label = m["label"]
        source = m["source"]
        target = m["target"]
        source_info = find_endpoint(source, participants, activations)
        target_info = find_endpoint(target, participants, activations)
        if source_info is None:
            error(f"message {m['id']} [{label}] has unknown source {source}")
        if target_info is None:
            error(f"message {m['id']} [{label}] has unknown target {target}")

        points = m["geometry"].get("points", [])
        by_as = {p.get("as"): p for p in points}
        source_point = by_as.get("sourcePoint")
        target_point = by_as.get("targetPoint")
        midpoints = [p for p in points if p.get("as") == "point"]

        if m["geometry"].get("relative") != "1":
            error(f"message {m['id']} [{label}] geometry must be relative=1")
        if source_point is None or target_point is None:
            error(f"message {m['id']} [{label}] missing sourcePoint/targetPoint")

        if "endArrow=block" not in style:
            error(f"message {m['id']} [{label}] must use endArrow=block")
        if style_value(style, "endSize") != "9":
            error(f"message {m['id']} [{label}] must use endSize=9")
        if style_value(style, "strokeWidth") != "1.5":
            warn(f"message {m['id']} [{label}] strokeWidth={style_value(style, 'strokeWidth')} (expected 1.5)")
        if style_value(style, "labelBackgroundColor") != "none":
            warn(f"message {m['id']} [{label}] labelBackgroundColor should be none")
        if style_value(style, "fontSize") != "16":
            warn(f"message {m['id']} [{label}] fontSize={style_value(style, 'fontSize')} (expected 16)")

        if m["kind"] == "self":
            if source != target:
                error(f"self-message {m['id']} must have source == target")
            if source_info is None or source_info["type"] != "activation":
                error(f"self-message {m['id']} must attach to an activation cell")
            if source_info is not None and source_info["type"] == "activation":
                right = source_info["abs_right"]
                left = source_info["abs_left"]
                if source_point and not approx(as_number(source_point.get("x")), right):
                    error(f"self-message {m['id']} sourcePoint.x must equal activation right edge {right}")
                if target_point and not approx(as_number(target_point.get("x")), right):
                    error(f"self-message {m['id']} targetPoint.x must equal activation right edge {right}")
                if len(midpoints) < 2:
                    error(f"self-message {m['id']} needs two Array waypoints")
                else:
                    xs = [as_number(p.get("x")) for p in midpoints]
                    ys = [as_number(p.get("y")) for p in midpoints]
                    if None not in xs and len({round(v, 1) for v in xs}) != 1:
                        error(f"self-message {m['id']} waypoints must share one x")
                    if xs and xs[0] is not None and xs[0] <= right + 50:
                        error(f"self-message {m['id']} waypoints must be > {right + 50:g}")
                    if source_point and ys and not approx(as_number(source_point.get("y")), min(ys)):
                        error(f"self-message {m['id']} sourcePoint.y must match first waypoint")
                    if target_point and ys and not approx(as_number(target_point.get("y")), max(ys)):
                        error(f"self-message {m['id']} targetPoint.y must match last waypoint")
                if label:
                    warn(f"self-message {m['id']} should use a separate text cell, not an edge label")
                if "edgeStyle=none" not in style:
                    error(f"self-message {m['id']} must use edgeStyle=none")
                if "endFill=1" not in style:
                    warn(f"self-message {m['id']} missing endFill=1")

                if source_point and source_info:
                    y1 = as_number(source_point.get("y"))
                    labels = [
                        t
                        for t in text_cells
                        if t.get("x") is not None
                        and t.get("y") is not None
                        and t.get("height") is not None
                        and t["x"] >= right + 8
                        and t["y"] + t["height"] <= (y1 or 0) + 2
                        and t["y"] >= (y1 or 0) - 60
                    ]
                    if not labels:
                        error(
                            f"self-message {m['id']} needs a text cell to the right "
                            f"(x >= {right + 8:g}, above y={y1:g})"
                        )
                    near_circles = [
                        c
                        for c in circles
                        if c.get("x") is not None
                        and c.get("y") is not None
                        and c["x"] + 20 <= left
                        and approx((c["y"] or 0) + 10, y1)
                    ]
                    if not near_circles:
                        error(
                            f"self-message {m['id']} needs a number circle left of "
                            f"activation left edge {left:g}"
                        )

        else:
            if "edgeStyle=sequenceEdgeStyle" not in style:
                error(f"message {m['id']} [{label}] must use edgeStyle=sequenceEdgeStyle")
            if m["kind"] == "dashed":
                if "dashed=1" not in style or "fixDash=1" not in style:
                    error(f"return message {m['id']} [{label}] must be dashed with fixDash")
                if "dashPattern=3 3" not in style:
                    error(f"return message {m['id']} [{label}] must use dashPattern=3 3")
            elif "dashed=1" in style:
                warn(f"solid message {m['id']} [{label}] unexpectedly has dashed=1")
            if not label:
                warn(f"normal message {m['id']} has no label")
            if len(midpoints) < 1:
                warn(f"message {m['id']} [{label}] has no midpoint waypoint; label may drift")

        # Endpoint alignment: activation edge or lifeline center.
        if source_info and source_point:
            x = as_number(source_point.get("x"))
            if source_info["type"] == "activation":
                left = source_info["abs_left"]
                right = source_info["abs_right"]
                if not (approx(x, left) or approx(x, right)):
                    error(
                        f"message {m['id']} [{label}] source x={x:g} "
                        f"not on activation edges {left:g}/{right:g}"
                    )
            else:
                center = endpoint_center(source_info)
                if not approx(x, center):
                    error(f"message {m['id']} [{label}] source x={x:g} not on lifeline center {center:g}")
        if target_info and target_point:
            x = as_number(target_point.get("x"))
            if target_info["type"] == "activation":
                left = target_info["abs_left"]
                right = target_info["abs_right"]
                if not (approx(x, left) or approx(x, right)):
                    error(
                        f"message {m['id']} [{label}] target x={x:g} "
                        f"not on activation edges {left:g}/{right:g}"
                    )
            else:
                center = endpoint_center(target_info)
                if not approx(x, center):
                    error(f"message {m['id']} [{label}] target x={x:g} not on lifeline center {center:g}")

        # Number circle near the sender for normal messages.
        if m["kind"] != "self" and source_info and source_point:
            sender_center = endpoint_center(source_info)
            y = as_number(source_point.get("y"))
            near = [
                c
                for c in circles
                if c.get("x") is not None
                and c.get("y") is not None
                and approx((c["x"] or 0) + 10, sender_center, 15)
                and approx((c["y"] or 0) + 10, y)
            ]
            if not near:
                warn(f"message {m['id']} [{label}] has no number circle near the sender")

    # --- frames -----------------------------------------------------------
    if not frames:
        warn("no alt/combined fragment found")
    for frame in frames:
        style = frame["style"]
        label = frame["label"]
        width = as_number(frame["width"]) or 0
        height = as_number(frame["height"]) or 0
        if "shape=umlFrame" not in style:
            error(f"frame [{label}] must use shape=umlFrame")
        if "dashed=1" not in style or "fixDash=1" not in style:
            error(f"frame [{label}] must be dashed with fixDash")
        if "dashPattern=2 2" not in style:
            error(f"frame [{label}] must use dashPattern=2 2")
        if style_value(style, "strokeWidth") != "2":
            warn(f"frame [{label}] strokeWidth={style_value(style, 'strokeWidth')} (expected 2)")
        if "pointerEvents=0" not in style:
            error(f"frame [{label}] must use pointerEvents=0")
        if "dropTarget=0" not in style:
            error(f"frame [{label}] must use dropTarget=0")
        if width <= 0 or height <= 0:
            error(f"frame [{label}] has invalid size {width}x{height}")
        condition_labels = [
            child
            for child in frame["children"]
            if child["kind"] == "text" and (child.get("value") or "").strip().startswith("[")
        ]
        lines = [child for child in frame["children"] if child["kind"] == "line"]
        if len(condition_labels) < 2:
            error(f"frame [{label}] needs at least two [condition] text children")
        if not lines:
            error(f"frame [{label}] needs a shape=line divider child")
        for line in lines:
            if line.get("width") is not None and not approx(as_number(line["width"]), width):
                warn(f"frame [{label}] divider width={line['width']} (frame width {width:g})")
        if label != "alt":
            warn(f"frame label is {label!r}; example uses 'alt'")
        frame_y = as_number(frame["y"]) or 0
        frame_bottom = frame_y + height
        inside = [
            m
            for m in messages
            if any(
                point.get("as") in ("sourcePoint", "targetPoint")
                and point.get("y") is not None
                and frame_y <= (as_number(point.get("y")) or 0) <= frame_bottom
                for point in m["geometry"].get("points", [])
            )
        ]
        if not inside:
            warn(f"frame [{label}] contains no message endpoints")

    # --- number circles ---------------------------------------------------
    if circles and len(circles) < len(messages):
        warn(f"number circles={len(circles)} < messages={len(messages)}")
    for circle in circles:
        style = circle["style"]
        width = as_number(circle["width"]) or 0
        height = as_number(circle["height"]) or 0
        if abs(width - 20) > 0.1 or abs(height - 20) > 0.1:
            warn(f"number circle {circle['id']} is {width:g}x{height:g} (expected 20x20)")
        if "ellipse" not in style or "aspect=fixed" not in style:
            error(f"number circle {circle['id']} must use ellipse;aspect=fixed")
        if style_value(style, "fontSize") != "12":
            warn(f"number circle {circle['id']} fontSize={style_value(style, 'fontSize')} (expected 12)")
        if "light-dark(#333333,#cccccc)" not in style:
            warn(f"number circle {circle['id']} should use light-dark(#333333,#cccccc) fill")

    # --- notes ------------------------------------------------------------
    for note in notes:
        if "shape=note" in note["style"]:
            warn(f"note [{note['label']}] uses shape=note; example uses plain rectangles")

    return finish(data, errors, warnings, strict)


def finish(data: dict[str, Any], errors: list[str], warnings: list[str], strict: bool) -> int:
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
    )
    for message in errors:
        print(f"ERROR: {message}")
    for message in warnings:
        print(f"WARN: {message}")
    if errors:
        print(f"FAILED: {len(errors)} error(s), {len(warnings)} warning(s)")
        return 1
    if strict and warnings:
        print(f"FAILED (strict): {len(warnings)} warning(s)")
        return 1
    print(f"OK: 0 errors, {len(warnings)} warning(s)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help=".drawio file")
    parser.add_argument("--page", type=int, default=0, help="0-based page index")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failure")
    args = parser.parse_args()

    try:
        model, page_name = load_model(args.file, args.page)
        data = collect(model, args.file, page_name)
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 2

    return validate(data, model, args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
