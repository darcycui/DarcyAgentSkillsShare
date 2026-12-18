#!/usr/bin/env python3
"""Validate a draw.io layered-architecture diagram against the extracted spec.

Usage:
    python3 validate_architecture.py FILE.drawio [--page N] [--strict]
        [--exports DIR]

Exit codes: 0 = no errors, 1 = errors (or warnings with --strict), 2 = parse error.
"""

from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from typing import Any

from dump_architecture_styles import collect, font_size, load_model, style_map, style_value

TOLERANCE = 2.0
PAGE_WIDTH = 1560.0
BAND_X = 40.0
BAND_WIDTH = 1240.0
FIRST_BAND_Y = 100.0
BAND_GAP = 56.0
LOOP_X = 1400.0
INLINE_15 = "font-size: 15px"

BAND_PALETTES = [
    ("#dae8fc", "#6c8ebf"),
    ("#ffe6cc", "#d79b00"),
    ("#d5e8d4", "#82b366"),
    ("#e1d5e7", "#9673a6"),
]
GREY_PALETTE = ("#eceff1", "#455a64")

BOX_STYLES = {
    "#dae8fc": ("#1976d2", "#0d47a1", "#5c6bc0"),
    "#ffe6cc": ("#f57c00", "#e65100", "#b26a00"),
    "#d5e8d4": ("#43a047", "#1b5e20", "#4c8c4a"),
    "#e1d5e7": ("#7e57c2", "#4527a0", "#6a5aa0"),
    "#eceff1": ("#607d8b", "#263238", "#607d8b"),
}

ROW_SPEC = {
    1: (400.0, 0.0),
    2: (400.0, 80.0),
    3: (340.0, 50.0),
    4: (270.0, 40.0),
    5: (212.0, 30.0),
    6: (178.0, 24.0),
}

TITLE_RE = re.compile(r"^[\u2460-\u2469] .+\u3000.+$")
SUBTITLE_COLOR_RE = re.compile(r'<br\s*/?>\s*<font[^>]*color="(#[0-9a-fA-F]{6})"', re.I)
BOLD_FIRST_RE = re.compile(r"^<font[^>]*>\s*<b[^>]*>")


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


def token_is(tokens: dict[str, str], key: str, expected: str) -> bool:
    return tokens.get(key) == expected


def expected_palette(index: int, total: int) -> tuple[str, str]:
    if index == total - 1:
        return GREY_PALETTE
    return BAND_PALETTES[index % len(BAND_PALETTES)]


def absolute_position(cid: str, by_id: dict[str, dict[str, Any]], seen: set[str]) -> tuple[float, float]:
    if cid in seen:
        return 0.0, 0.0
    seen.add(cid)
    vertex = by_id[cid]
    geo = vertex["geometry"]
    x = as_number(geo.get("x")) or 0.0
    y = as_number(geo.get("y")) or 0.0
    parent = vertex.get("parent")
    if parent in by_id:
        px, py = absolute_position(parent, by_id, seen)
        return px + x, py + y
    return x, y


def content_bbox(data: dict[str, list[dict[str, Any]]]) -> tuple[float, float, float, float]:
    by_id = {vertex["id"]: vertex for vertex in data["vertices"]}
    xs: list[float] = []
    ys: list[float] = []
    for vertex in data["vertices"]:
        x, y = absolute_position(vertex["id"], by_id, set())
        width = as_number(vertex["geometry"].get("width")) or 0.0
        height = as_number(vertex["geometry"].get("height")) or 0.0
        xs.extend((x, x + width))
        ys.extend((y, y + height))
    for edge in data["edges"]:
        for point in edge.get("points", []):
            if point.get("x") is not None and point.get("y") is not None:
                xs.append(float(point["x"]))
                ys.append(float(point["y"]))
    if not xs or not ys:
        return 0.0, 0.0, 0.0, 0.0
    return min(xs), min(ys), max(xs), max(ys)


def validate_exports(
    path: Path,
    data: dict[str, list[dict[str, Any]]],
    exports: Path,
    error,
    warn,
    info,
) -> None:
    png = exports / f"{path.stem}.png"
    svg = exports / f"{path.stem}.svg"
    if not png.exists():
        error(f"missing export {png}")
    if not svg.exists():
        error(f"missing export {svg}")

    if png.exists():
        try:
            from PIL import Image
        except Exception:  # noqa: BLE001
            info("Pillow is not installed; skipped PNG pixel checks")
        else:
            image = Image.open(png).convert("RGB")
            for xy in ((5, 5), (image.width - 6, 5), (5, image.height - 6), (image.width - 6, image.height - 6)):
                if image.getpixel(xy) != (255, 255, 255):
                    error(f"PNG corner {xy} is not white: {image.getpixel(xy)}")
            min_x, min_y, max_x, max_y = content_bbox(data)
            expected_w = (max_x - min_x) + 80.0
            expected_h = (max_y - min_y) + 80.0
            if abs(image.width - expected_w) > 15 or abs(image.height - expected_h) > 15:
                warn(
                    f"PNG size {image.width}x{image.height} is not content bbox + 80 "
                    f"({expected_w:g}x{expected_h:g}); check 100% scale and -b 40"
                )

    if svg.exists():
        text = svg.read_text(encoding="utf-8", errors="ignore")
        if not re.search(r"background:\s*#ffffff", text, re.I):
            error(f"SVG {svg} does not declare background: #ffffff")
        if "mxfile" not in text and "mxGraphModel" not in text:
            warn(f"SVG {svg} may not embed the diagram XML; export with -e")


def validate(
    path: Path,
    model: ET.Element,
    data: dict[str, list[dict[str, Any]]],
    strict: bool,
    exports: Path | None,
) -> int:
    errors: list[str] = []
    warnings: list[str] = []
    infos: list[str] = []

    def error(message: str) -> None:
        errors.append(message)

    def warn(message: str) -> None:
        warnings.append(message)

    def info(message: str) -> None:
        infos.append(message)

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

    background = (model.get("background") or "").strip().lower()
    if background not in ("#ffffff", "#fff", "white"):
        error(f'mxGraphModel background must be "#ffffff", got "{model.get("background") or "none"}"')
    if not approx(model.get("pageWidth"), PAGE_WIDTH):
        error(f'pageWidth must be {PAGE_WIDTH:g}, got {model.get("pageWidth") or "unset"}')
    if model.get("pageScale") not in (None, "1"):
        error(f'pageScale must be 1, got {model.get("pageScale")}')
    if model.get("shadow") not in (None, "0"):
        error(f'shadow must be 0, got {model.get("shadow")}')
    if model.get("page") not in (None, "0"):
        error(f'page must be 0, got {model.get("page")}')
    if model.get("grid") not in (None, "0"):
        error(f'grid must be 0, got {model.get("grid")}')

    vertices = data["vertices"]
    edges = data["edges"]
    vertex_ids = {vertex["id"] for vertex in vertices}

    titles = [v for v in vertices if v["kind"] == "title"]
    if len(titles) != 1:
        error(f"expected exactly 1 title, got {len(titles)}")
    for title in titles:
        tokens = style_map(title["style"])
        geo = title["geometry"]
        if not token_is(tokens, "fontSize", "26"):
            error(f'title [{title["id"]}] must use fontSize=26')
        if not token_is(tokens, "fontStyle", "1"):
            error(f'title [{title["id"]}] must use fontStyle=1')
        if tokens.get("fontColor") != "#1f2d3d":
            error(f'title [{title["id"]}] fontColor must be #1f2d3d')
        if tokens.get("align") != "center":
            error(f'title [{title["id"]}] must be centered')
        if not (approx(geo.get("x"), 40) and approx(geo.get("y"), 10)
                and approx(geo.get("width"), 1240) and approx(geo.get("height"), 36)):
            error(f'title [{title["id"]}] geometry must be (40,10,1240,36)')
        if not title["text"]:
            error(f'title [{title["id"]}] is empty')

    subtitles = [v for v in vertices if v["kind"] == "subtitle"]
    if len(subtitles) != 1:
        error(f"expected exactly 1 subtitle, got {len(subtitles)}")
    for subtitle in subtitles:
        tokens = style_map(subtitle["style"])
        geo = subtitle["geometry"]
        if tokens.get("fontColor") != "#78909c":
            error(f'subtitle [{subtitle["id"]}] fontColor must be #78909c')
        if not (approx(geo.get("x"), 40) and approx(geo.get("y"), 54)
                and approx(geo.get("width"), 1240) and approx(geo.get("height"), 24)):
            error(f'subtitle [{subtitle["id"]}] geometry must be (40,54,1240,24)')
        if INLINE_15 not in subtitle["value"]:
            error(f'subtitle [{subtitle["id"]}] must render at 15px inline')

    bands = sorted(
        (v for v in vertices if v["kind"] == "layer-band"),
        key=lambda v: v["geometry"].get("y") or 0,
    )
    if len(bands) < 2:
        error(f"expected at least 2 layer bands, got {len(bands)}")

    band_by_id = {band["id"]: band for band in bands}
    band_index = {band["id"]: index for index, band in enumerate(bands)}
    nested_by_parent: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for vertex in vertices:
        if vertex["kind"] == "nested-container":
            nested_by_parent[vertex["parent"] or ""].append(vertex)

    previous_y: float | None = None
    previous_h: float | None = None
    for index, band in enumerate(bands):
        tokens = style_map(band["style"])
        geo = band["geometry"]
        label = band["text"] or band["id"]
        fill = tokens.get("fillColor")
        stroke = tokens.get("strokeColor")
        has_nested = bool(nested_by_parent.get(band["id"]))
        allowed_heights = (160.0,) if has_nested else (120.0, 192.0)

        if not approx(geo.get("x"), BAND_X):
            error(f'band [{label}] x must be {BAND_X:g}')
        if not approx(geo.get("width"), BAND_WIDTH):
            error(f'band [{label}] width must be {BAND_WIDTH:g}')
        if not any(approx(geo.get("height"), height) for height in allowed_heights):
            error(f"band [{label}] height must be one of {allowed_heights}, got {geo.get('height')}")
        expected_y = FIRST_BAND_Y if previous_y is None else previous_y + (previous_h or 0) + BAND_GAP
        if not approx(geo.get("y"), expected_y):
            error(f'band [{label}] y must be {expected_y:g}, got {geo.get("y")}')
        for key, value in (
            ("startSize", "36"),
            ("rounded", "1"),
            ("arcSize", "2"),
            ("strokeWidth", "2"),
            ("container", "1"),
            ("collapsible", "0"),
        ):
            if not token_is(tokens, key, value):
                error(f'band [{label}] must set {key}={value}')
        expected_fill, expected_stroke = expected_palette(index, len(bands))
        if fill != expected_fill or stroke != expected_stroke:
            error(
                f"band [{label}] palette must be {expected_fill}/{expected_stroke}, "
                f"got {fill or 'none'}/{stroke or 'none'}"
            )
        if (fill, stroke) == GREY_PALETTE and tokens.get("fontColor") != "#263238":
            error(f'band [{label}] grey band must use fontColor=#263238')
        if not TITLE_RE.match(band["value"]):
            error(f"band [{label}] title must look like '① 接入层　Access Layer'")
        previous_y, previous_h = as_number(geo.get("y")), as_number(geo.get("height"))

    components = [v for v in vertices if v["kind"] == "component"]
    if not components:
        error("no component cards found")

    for component in components:
        label = component["text"] or component["id"]
        band = band_by_id.get(component["parent"] or "")
        if band is None:
            error(f"component [{label}] parent must be a layer band")
            continue
        band_tokens = style_map(band["style"])
        box_style = BOX_STYLES.get(band_tokens.get("fillColor") or "")
        if box_style is None:
            continue
        expected_stroke, expected_text, expected_subtitle = box_style
        tokens = style_map(component["style"])
        geo = component["geometry"]
        if not approx(geo.get("height"), 52):
            error(f"component [{label}] height must be 52")
        if not (approx(geo.get("y"), 50) or approx(geo.get("y"), 126)):
            error(f"component [{label}] y must be 50 or 126")
        if not token_is(tokens, "rounded", "1"):
            error(f"component [{label}] must use rounded=1")
        if not token_is(tokens, "arcSize", "8"):
            error(f"component [{label}] must use arcSize=8")
        if tokens.get("fillColor") != "#ffffff":
            error(f"component [{label}] fillColor must be #ffffff")
        if not token_is(tokens, "strokeWidth", "1.5"):
            error(f"component [{label}] must use strokeWidth=1.5")
        if tokens.get("strokeColor") != expected_stroke:
            error(f"component [{label}] strokeColor must be {expected_stroke}")
        if tokens.get("fontColor") != expected_text:
            error(f"component [{label}] fontColor must be {expected_text}")
        value = component["value"]
        if INLINE_15 not in value:
            error(f"component [{label}] must render at 15px inline")
        if not BOLD_FIRST_RE.match(value):
            error(f"component [{label}] first line must be bold")
        if "<br" not in value:
            error(f"component [{label}] must have a subtitle line")
        match = SUBTITLE_COLOR_RE.search(value)
        if not match:
            error(f"component [{label}] subtitle must set a font color")
        elif match.group(1).lower() != expected_subtitle:
            error(
                f"component [{label}] subtitle color must be {expected_subtitle}, "
                f"got {match.group(1)}"
            )

    components_by_band: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for component in components:
        if component["parent"] in band_by_id:
            components_by_band[component["parent"]].append(component)

    for band in bands:
        label = band["text"] or band["id"]
        direct = components_by_band.get(band["id"], [])
        has_nested = bool(nested_by_parent.get(band["id"]))
        if not direct and not has_nested:
            warn(f"band [{label}] has no component cards")
            continue

        rows: dict[float, list[dict[str, Any]]] = defaultdict(list)
        for component in direct:
            y = as_number(component["geometry"].get("y"))
            if y is not None:
                rows[y].append(component)
        if 126.0 in rows:
            if 50.0 not in rows:
                error(f"band [{label}] has a second row but no first row")
            if not approx(band["geometry"].get("height"), 192):
                error(f"band [{label}] with two rows must be 192 high")
        elif not has_nested and not approx(band["geometry"].get("height"), 120):
            error(f"band [{label}] with one row must be 120 high")

        for row_y, row in rows.items():
            count = len(row)
            if count > 6:
                error(f"band [{label}] row at y={row_y:g} has {count} cards; split into two rows")
                continue
            expected_width, expected_gap = ROW_SPEC[count]
            xs: list[float] = []
            for component in row:
                geo = component["geometry"]
                if not approx(geo.get("width"), expected_width):
                    error(
                        f"band [{label}] row of {count} cards must be {expected_width:g} wide, "
                        f"card [{component['id']}] is {geo.get('width')}"
                    )
                xs.append(as_number(geo.get("x")) or 0.0)
            xs.sort()
            for left, right in zip(xs, xs[1:]):
                if not approx(right - (left + expected_width), expected_gap):
                    error(
                        f"band [{label}] row of {count} cards must have {expected_gap:g}px gaps, "
                        f"got {right - (left + expected_width):g}"
                    )
            total = count * expected_width + (count - 1) * expected_gap
            start = (BAND_WIDTH - total) / 2
            if not approx(xs[0], start):
                error(f"band [{label}] row of {count} cards must start at x={start:g}, got {xs[0]:g}")

    for vertex in vertices:
        if vertex["kind"] == "third-party":
            geo = vertex["geometry"]
            tokens = style_map(vertex["style"])
            label = vertex["text"] or vertex["id"]
            if not (approx(geo.get("width"), 180) and approx(geo.get("height"), 80)):
                error(f"third-party [{label}] must be 180x80")
            if tokens.get("fillColor") != "#fff2cc" or tokens.get("strokeColor") != "#d6b656":
                error(f"third-party [{label}] must use #fff2cc/#d6b656")
            if INLINE_15 not in vertex["value"]:
                error(f"third-party [{label}] must render at 15px inline")
        elif vertex["kind"] == "cloud-platform":
            geo = vertex["geometry"]
            tokens = style_map(vertex["style"])
            label = vertex["text"] or vertex["id"]
            if tokens.get("shape") != "cloud":
                error(f"cloud [{label}] must use shape=cloud")
            if not (approx(geo.get("width"), 220) and approx(geo.get("height"), 110)):
                error(f"cloud [{label}] must be 220x110")
            if tokens.get("fillColor") != "#dae8fc" or tokens.get("strokeColor") != "#6c8ebf":
                error(f"cloud [{label}] must use #dae8fc/#6c8ebf")
            if INLINE_15 not in vertex["value"]:
                error(f"cloud [{label}] must render at 15px inline")
        elif vertex["kind"] == "nested-container":
            geo = vertex["geometry"]
            tokens = style_map(vertex["style"])
            label = vertex["text"] or vertex["id"]
            if not approx(geo.get("height"), 76):
                error(f"nested container [{label}] height must be 76")
            if not approx(geo.get("y"), 44):
                error(f"nested container [{label}] y must be 44")
            if not token_is(tokens, "dashed", "1"):
                error(f"nested container [{label}] must use dashed=1")
            if tokens.get("fillColor") != "#ffffff":
                error(f"nested container [{label}] fillColor must be #ffffff")

    solid_edges = [edge for edge in edges if not edge["dashed"]]
    dashed_edges = [edge for edge in edges if edge["dashed"]]

    def check_solid_style(edge: dict[str, Any]) -> None:
        tokens = style_map(edge["style"])
        name = f"edge {edge['id']}"
        for key, value in (
            ("edgeStyle", "orthogonalEdgeStyle"),
            ("rounded", "0"),
            ("strokeColor", "#546e7a"),
            ("strokeWidth", "2"),
            ("endArrow", "block"),
            ("endFill", "1"),
            ("exitX", "0.5"),
            ("exitY", "1"),
            ("entryX", "0.5"),
            ("entryY", "0"),
            ("labelBackgroundColor", "#ffffff"),
            ("fontSize", "12"),
        ):
            if not token_is(tokens, key, value):
                error(f"{name} must set {key}={value}")
        if not edge["label"]:
            warn(f"{name} has no label")
        elif len(edge["label"]) > 12:
            warn(f"{name} label is {len(edge['label'])} characters; keep it at most 12")
        if edge["geometry"].get("relative") != "1":
            error(f"{name} geometry must be relative=1")

    canonical_pairs: set[str] = set()
    for index in range(len(bands) - 1):
        upper = bands[index]
        lower = bands[index + 1]
        matches = [
            edge for edge in solid_edges
            if edge["source"] == upper["id"] and edge["target"] == lower["id"]
        ]
        if not matches:
            error(f"missing solid arrow {upper['id']} -> {lower['id']}")
        elif len(matches) > 1:
            warn(f"multiple solid arrows {upper['id']} -> {lower['id']}; keep one")
        for edge in matches:
            canonical_pairs.add(edge["id"])
            check_solid_style(edge)

    for edge in solid_edges:
        if edge["id"] in canonical_pairs:
            continue
        check_solid_style(edge)
        source_index = band_index.get(edge["source"])
        target_index = band_index.get(edge["target"])
        if source_index is not None and target_index is not None and source_index > target_index:
            error(f"edge {edge['id']} points upward; use a dashed result-callback loop")
        else:
            warn(f"edge {edge['id']} is an extra solid arrow; the example only has layer arrows")

    if len(dashed_edges) > 1:
        warn(f"found {len(dashed_edges)} dashed loops; merge them into one result-callback loop")

    badges = [v for v in vertices if v["kind"] == "feedback-label"]
    if dashed_edges and len(badges) != len(dashed_edges):
        error(f"expected {len(dashed_edges)} feedback badge(s), got {len(badges)}")

    for edge in dashed_edges:
        tokens = style_map(edge["style"])
        name = f"edge {edge['id']}"
        for key, value in (
            ("edgeStyle", "orthogonalEdgeStyle"),
            ("rounded", "1"),
            ("dashed", "1"),
            ("dashPattern", "8 6"),
            ("strokeColor", "#b85450"),
            ("strokeWidth", "2"),
            ("endArrow", "block"),
            ("endFill", "1"),
            ("exitX", "1"),
            ("exitY", "0.5"),
            ("entryX", "1"),
            ("entryY", "0.5"),
            ("fillColor", "#f8cecc"),
        ):
            if not token_is(tokens, key, value):
                error(f"{name} must set {key}={value}")
        source = band_by_id.get(edge["source"])
        target = band_by_id.get(edge["target"])
        if source is None or target is None:
            error(f"{name} must connect two layer bands")
            continue
        if (band_index[edge["source"]] <= band_index[edge["target"]]):
            error(f"{name} must point from a lower band to an upper band")
        source_y = (as_number(source["geometry"].get("y")) or 0.0) + 60
        target_y = (as_number(target["geometry"].get("y")) or 0.0) + 60
        points = edge.get("points", [])
        if len(points) != 2:
            error(f"{name} must have exactly 2 waypoints")
        else:
            for point in points:
                if not approx(point.get("x"), LOOP_X):
                    error(f"{name} waypoint x must be {LOOP_X:g}")
            point_ys = sorted(float(p.get("y") or 0) for p in points)
            if not approx(point_ys[0], min(source_y, target_y)) or not approx(point_ys[1], max(source_y, target_y)):
                error(
                    f"{name} waypoints must sit at band centers y={min(source_y, target_y):g} "
                    f"and y={max(source_y, target_y):g}"
                )
        if badges:
            expected_badge_y = (source_y + target_y) / 2 - 12
            badge = badges[0]
            geo = badge["geometry"]
            badge_tokens = style_map(badge["style"])
            if not (approx(geo.get("width"), 131) and approx(geo.get("height"), 28)):
                error(f"feedback badge [{badge['id']}] must be 131x28")
            if not approx(geo.get("x"), 1408):
                error(f"feedback badge [{badge['id']}] x must be 1408")
            if not approx(geo.get("y"), expected_badge_y):
                error(f"feedback badge [{badge['id']}] y must be {expected_badge_y:g}")
            if badge_tokens.get("fillColor") != "#f8cecc" or badge_tokens.get("strokeColor") != "#b85450":
                error(f"feedback badge [{badge['id']}] must use #f8cecc/#b85450")
            if INLINE_15 not in badge["value"]:
                error(f"feedback badge [{badge['id']}] must render at 15px inline")

    if badges and not dashed_edges:
        warn("feedback badge exists without a dashed loop")

    extension_symbols = [
        vertex for vertex in vertices
        if vertex["kind"] in ("third-party", "cloud-platform")
    ]
    legends = [v for v in vertices if v["kind"] == "legend"]
    legend_required = bool(dashed_edges or extension_symbols)
    if legend_required and not legends:
        error("add a legend when the diagram uses a dashed loop or extension symbols")
    if len(legends) > 1:
        warn(f"expected at most 1 legend, got {len(legends)}")
    if legends:
        legend = legends[0]
        tokens = style_map(legend["style"])
        geo = legend["geometry"]
        if tokens.get("fontColor") != "#90a4ae":
            error(f'legend [{legend["id"]}] fontColor must be #90a4ae')
        if not token_is(tokens, "fontSize", "12"):
            error(f'legend [{legend["id"]}] must use fontSize=12')
        if not (approx(geo.get("x"), 40) and approx(geo.get("width"), 1000) and approx(geo.get("height"), 24)):
            error(f'legend [{legend["id"]}] geometry must start at x=40 with 1000x24')
        if bands:
            last = bands[-1]
            last_geo = last["geometry"]
            expected_y = (as_number(last_geo.get("y")) or 0.0) + (as_number(last_geo.get("height")) or 0.0) + 20
            if not approx(geo.get("y"), expected_y):
                error(f'legend [{legend["id"]}] y must be {expected_y:g}')
        if solid_edges and "实线" not in legend["text"]:
            warn(f'legend [{legend["id"]}] should explain the solid arrows')
        if dashed_edges and "虚线" not in legend["text"]:
            warn(f'legend [{legend["id"]}] should explain the dashed loop')
        if not legend_required:
            warn(f'legend [{legend["id"]}] is optional here; remove it or add dashed/symbol semantics')

    if bands:
        last = bands[-1]
        last_geo = last["geometry"]
        expected_height = max(
            1000.0,
            (as_number(last_geo.get("y")) or 0.0) + (as_number(last_geo.get("height")) or 0.0) + 76,
        )
        page_height = as_number(model.get("pageHeight"))
        if page_height is not None and page_height < expected_height - TOLERANCE:
            warn(f"pageHeight {page_height:g} is shorter than the required {expected_height:g}")

    for edge in edges:
        if not edge["source"] or not edge["target"]:
            error(f"edge {edge['id']} must have both source and target")
        if edge["source"] and edge["source"] not in vertex_ids:
            error(f"edge {edge['id']} source {edge['source']} is not a vertex")
        if edge["target"] and edge["target"] not in vertex_ids:
            error(f"edge {edge['id']} target {edge['target']} is not a vertex")

    for vertex in vertices:
        if vertex["kind"] == "other":
            warn(f'unclassified vertex [{vertex["id"]}] style={vertex["style"]}')

    if exports is not None:
        validate_exports(path, data, exports, error, warn, info)

    if strict and warnings:
        errors.extend(f"(strict) {warning}" for warning in warnings)
        warnings = []

    for message in errors:
        print(f"ERROR: {message}")
    for message in warnings:
        print(f"WARN:  {message}")
    for message in infos:
        print(f"INFO:  {message}")
    print(f"Result: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 0 if not errors else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="path to a .drawio file")
    parser.add_argument("--page", type=int, default=0, help="diagram page index (default 0)")
    parser.add_argument("--strict", action="store_true", help="treat warnings as errors")
    parser.add_argument(
        "--exports",
        type=Path,
        default=None,
        help="directory holding <name>.png and <name>.svg",
    )
    args = parser.parse_args(argv)

    try:
        model, _ = load_model(args.file, args.page)
        data = collect(model)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    return validate(args.file, model, data, args.strict, args.exports)


if __name__ == "__main__":
    raise SystemExit(main())