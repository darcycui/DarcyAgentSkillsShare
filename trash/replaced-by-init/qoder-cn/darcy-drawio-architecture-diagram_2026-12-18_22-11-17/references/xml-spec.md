# DrawIO Layered Architecture XML Spec

Extracted from `assets/CCenter架构图.drawio` (draw.io 32.6.10). All coordinates
are absolute on layer `1` unless the cell is a child of a layer band. Styles are
copied verbatim from the example and must not be normalized or reordered.

## Source Inventory

| Metric | Value |
|---|---|
| Pages | 1, uncompressed `<mxGraphModel>` |
| Vertices | 27: 1 title, 1 subtitle, 5 layer bands, 18 component cards, 1 feedback badge, 1 legend |
| Edges | 5: 4 solid vertical layer arrows, 1 dashed result-callback loop |
| Model | `grid=0`, `page=0`, `pageScale=1`, `pageWidth=1560`, `pageHeight=1000`, `shadow=0` |
| Background | `background="#ffffff"` (required for a white SVG) |
| Margins | left 40; content column 1240 wide; right edge 1280; loop lane x=1400; legend baseline y=944 |
| Vertical rhythm | first band y=100; band 120 high; 56 gap; pitch 176 |

## Canvas Skeleton

```xml
<mxfile host="Electron">
  <diagram id="architecture" name="架构图">
    <mxGraphModel dx="1990" dy="1165" grid="0" gridSize="10" guides="1"
                  tooltips="1" connect="1" arrows="1" fold="0" page="0"
                  pageScale="1" pageWidth="1560" pageHeight="1000"
                  background="#ffffff" math="0" shadow="0">
      <root>
        <mxCell id="0" />
        <mxCell id="1" parent="0" />
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>
```

- Never emit XML comments inside a `.drawio` file.
- Keep `background="#ffffff"`; without it the PNG stays white but the SVG is
  transparent.
- `page="0"` means draw.io exports the content bounding box, not the page frame.
  The page values still define the intended white canvas.
- Replace the `diagram` name with the diagram title.

## Layer Layout

For `N` layers (top to bottom), index `i = 0..N-1`:

| Element | Formula |
|---|---|
| Layer band y | `100 + 176*i` |
| Layer band geometry | `x=40`, `width=1240`, `height=120` |
| Gap between bands | 56 |
| Page height | `max(1000, y_last + 196)` |
| Legend y | `y_last + 140` |
| Title | `(40, 10, 1240, 36)` |
| Subtitle | `(40, 54, 1240, 24)` |
| Loop lane | `x=1400` |

Inside a band, `y=0` starts at the top border:

- header strip: `0..36` (`startSize=36`)
- component card: `y=50`, `height=52`
- bottom clearance: `18`

The band title is `① 接入层　Access Layer`: circled number, one space, Chinese
name, one full-width space (U+3000), English name. Circled numbers run ①–⑩.

## Style Tokens

Copy exactly. The example has no trailing semicolon.

```text
title:      text;html=1;strokeColor=none;fillColor=none;align=center;verticalAlign=middle;whiteSpace=wrap;rounded=0;fontSize=26;fontStyle=1;fontColor=#1f2d3d
subtitle:   text;html=1;strokeColor=none;fillColor=none;align=center;verticalAlign=middle;whiteSpace=wrap;rounded=0;fontSize=13;fontColor=#78909c
layer-band: swimlane;html=1;startSize=36;fillColor=<band-fill>;strokeColor=<band-stroke>;strokeWidth=2;rounded=1;arcSize=2;fontSize=16;fontStyle=1;align=left;spacingLeft=18;verticalAlign=middle;container=1;collapsible=0
component:  rounded=1;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=<box-stroke>;strokeWidth=1.5;arcSize=8;fontSize=<12|13|14>;fontColor=<box-text>
edge:       edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#546e7a;strokeWidth=2;endArrow=block;endFill=1;exitX=0.5;exitY=1;exitDx=0;exitDy=0;entryX=0.5;entryY=0;entryDx=0;entryDy=0;labelBackgroundColor=#ffffff;fontSize=12;fontColor=#455a64
feedback:   edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;dashed=1;dashPattern=8 6;strokeColor=#b85450;strokeWidth=2;endArrow=block;endFill=1;exitX=1;exitY=0.5;exitDx=0;exitDy=0;entryX=1;entryY=0.5;entryDx=0;entryDy=0;fillColor=#f8cecc
badge:      text;html=1;strokeColor=#b85450;fillColor=#f8cecc;align=center;verticalAlign=middle;whiteSpace=wrap;rounded=0;fontSize=13
legend:     text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;whiteSpace=wrap;rounded=0;fontSize=12;fontColor=#90a4ae
```

The grey infrastructure band additionally sets `fontColor=#263238` at the end of
its layer-band style. Other bands omit `fontColor` and render the title black.

## Colors

| Layer | Band fill / stroke | Card stroke | Card title | Card subtitle |
|---|---|---|---|---|
| 1 blue | `#dae8fc` / `#6c8ebf` | `#1976d2` | `#0d47a1` | `#5c6bc0` |
| 2 orange | `#ffe6cc` / `#d79b00` | `#f57c00` | `#e65100` | `#b26a00` |
| 3 green | `#d5e8d4` / `#82b366` | `#43a047` | `#1b5e20` | `#4c8c4a` |
| 4 purple | `#e1d5e7` / `#9673a6` | `#7e57c2` | `#4527a0` | `#6a5aa0` |
| 5 grey (bottom) | `#eceff1` / `#455a64` | `#607d8b` | `#263238` | `#607d8b` |

Shared tokens:

| Role | Color |
|---|---|
| Title | `#1f2d3d` |
| Subtitle | `#78909c` |
| Solid edge | `#546e7a` (2 px) |
| Edge label | `#455a64` (12 px, white label background) |
| Feedback line | `#b85450` (2 px dashed) |
| Feedback badge | fill `#f8cecc`, stroke `#b85450` |
| Legend | `#90a4ae` (12 px) |
| Card fill | `#ffffff` always |

Color assignment for `N` layers: non-bottom layers cycle blue → orange → green →
purple in order. The bottom infrastructure/platform layer is always grey. For
`N > 5` the cycle repeats for middle layers (`blue, orange, green, purple, blue,
…, grey`). Never invent new palettes.

## Component Cards

Cards are children of a layer band, so their coordinates are band-relative.

| Cards in row | Width | Gap | First x |
|---|---|---|---|
| 1 | 400 | — | 420 |
| 2 | 400 | 80 | 180 |
| 3 | 340 | 50 | 60 |
| 4 (extension) | 270 | 40 | 20 |
| 5 | 212 | 30 | 30 |
| 6 | 178 | 24 | 26 |

`first_x = (1240 - (n * width + (n - 1) * gap)) / 2`. Height is always 52 and
`y=50`. Keep the row optically centered; tolerance is 2 px.

Base `fontSize` in the style follows the example: 14 for 400-wide cards, 13 for
340/212, 12 for 178. **The rendered size is 15 px for every card** because the
value wraps each card in `<font style="font-size: 15px;">`.

Card label template:

```xml
<mxCell id="l1a" parent="l1"
  style="rounded=1;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#1976d2;strokeWidth=1.5;arcSize=8;fontSize=14;fontColor=#0d47a1"
  value="&lt;font style=&quot;font-size: 15px;&quot;&gt;&lt;b&gt;CarCCenterManager&lt;/b&gt;&lt;br&gt;&lt;font color=&quot;#5c6bc0&quot;&gt;CCenterSDK · 客户端接入&lt;/font&gt;&lt;/font&gt;"
  vertex="1">
  <mxGeometry x="180" y="50" width="400" height="52" as="geometry" />
</mxCell>
```

- First line: component name, bold.
- Second line: one or two short Chinese phrases joined by ` · `, in the layer's
  subtitle color.
- Both lines inherit 15 px. Do not set a smaller size on the subtitle font.
- Escape `<`, `>`, and quotes in XML attributes; use `<br>` for the break.

## Layer Edges

One solid arrow per adjacent layer pair, band center to band center:

```xml
<mxCell id="e1" parent="1" source="l1" target="l2" edge="1"
  style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#546e7a;strokeWidth=2;endArrow=block;endFill=1;exitX=0.5;exitY=1;exitDx=0;exitDy=0;entryX=0.5;entryY=0;entryDx=0;entryDy=0;labelBackgroundColor=#ffffff;fontSize=12;fontColor=#455a64"
  value="调用 AIDL 接口">
  <mxGeometry relative="1" as="geometry" />
</mxCell>
```

- Edge labels are allowed in architecture diagrams (unlike the flowchart spec).
  Keep them at 12 px, white background, and at most 12 characters.
- Direction is top-down: source is the upper band, target is the lower band.
- Arrowheads: `endArrow=block;endFill=1`. Never use open or none.

## Feedback Loop

When results or callbacks flow back to an upper layer, add one dashed loop on
the right side of the bands:

```xml
<mxCell id="e5" parent="1" source="l4" target="l2" edge="1"
  style="edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;dashed=1;dashPattern=8 6;strokeColor=#b85450;strokeWidth=2;endArrow=block;endFill=1;exitX=1;exitY=0.5;exitDx=0;exitDy=0;entryX=1;entryY=0.5;entryDx=0;entryDy=0;fillColor=#f8cecc">
  <mxGeometry relative="1" as="geometry">
    <Array as="points">
      <mxPoint x="1400" y="688" />
      <mxPoint x="1400" y="336" />
    </Array>
  </mxGeometry>
</mxCell>
```

- Both waypoints share `x=1400`; `y` equals the vertical center of the source
  and target bands (`band_y + 60`).
- Keep a single loop per diagram; merge multiple return flows into one
  "结果回调" loop.
- Add a separate badge cell, never an edge label:

```xml
<mxCell id="fb_label" parent="1"
  style="text;html=1;strokeColor=#b85450;fillColor=#f8cecc;align=center;verticalAlign=middle;whiteSpace=wrap;rounded=0;fontSize=13"
  value="&lt;font style=&quot;font-size: 15px;&quot;&gt;结果回调&lt;/font&gt;"
  vertex="1">
  <mxGeometry x="1408" y="500" width="131" height="28" as="geometry" />
</mxCell>
```

`y = (source_center + target_center) / 2 - 12`. In the example the centers are
688 and 336, so the badge sits at `y=500`.

## Legend

Required when the diagram has a dashed loop or an extension symbol (circle or
cloud). The example includes it even with only the dashed loop.

```xml
<mxCell id="legend" parent="1"
  style="text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;whiteSpace=wrap;rounded=0;fontSize=12;fontColor=#90a4ae"
  value="实线箭头：自上而下的调用 / 依赖方向　·　红色虚线：运行时结果回传契约层（listener 回调）"
  vertex="1">
  <mxGeometry x="40" y="944" width="1000" height="24" as="geometry" />
</mxCell>
```

`y = last_band_y + 140`. Keep the text factual and use U+3000 between segments.

## Extension Symbols

Not present in the example; use these conventions when the request needs them.

| Meaning | Shape | Size | Style |
|---|---|---|---|
| Service / module | rounded rectangle | 400×52 or the card widths above | same as `component` |
| Third party | ellipse | 180×80 | `ellipse;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;strokeWidth=1.5;fontSize=15;fontColor=#7f6000` |
| Cloud platform | cloud | 220×110 | `shape=cloud;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;strokeWidth=1.5;fontSize=15;fontColor=#0d47a1` |
| Data flow | arrow | — | the solid `edge` token above |

Wrap ellipse and cloud labels in `<font style="font-size: 15px;">` as well. When
any extension symbol is present, the legend must name it, for example:
`圆角矩形=服务/模块　·　圆形=第三方　·　云朵=云平台　·　实线=调用/依赖　·　虚线=结果回调`.

## Nested Submodules

A nested module group stays inside its band and reuses the band's card stroke:

```text
container: swimlane;html=1;startSize=26;fillColor=#ffffff;strokeColor=<box-stroke>;strokeWidth=1.5;rounded=1;arcSize=6;fontSize=13;fontStyle=1;fontColor=<box-text>;container=1;collapsible=0;dashed=1
```

- Place the container at `y=44`; give it `height=76` and a width from the card
  table.
- Put inner items at `y=28`, `height=34` inside the container, 12 px apart, as
  borderless `text` cells or small rounded rectangles.
- Inner labels are still 15 px.
- A band that contains nested groups grows to `height=160`; keep the following
  gap at 56, so the next band starts at `band_y + 216`.

## More Than Six Cards

Split the layer into two rows instead of shrinking the font:

- Row 1: `y=50`; row 2: `y=126` (row gap 24).
- Band height becomes `192`.
- Keep the same width/gap table per row and center each row independently.
- The following band still starts 56 px below.

## Typography

| Text | Rule |
|---|---|
| Diagram title | 26 px, bold, `#1f2d3d` |
| Subtitle | style 13 px + inline 15 px, `#78909c` |
| Band title | 16 px, bold; grey band uses `#263238` |
| Card name | 15 px inline, bold |
| Card subtitle | 15 px inline, layer subtitle color |
| Edge label | 12 px, `#455a64`, white label background |
| Feedback badge | style 13 px + inline 15 px |
| Legend | 12 px, `#90a4ae` |

Set `html=1` on every vertex. Inline font sizes are the source of truth; style
`fontSize` values 12–14 only mirror the example and are not the rendered size.

## Export Contract

Render and export only through a draw.io capability: the `drawio_local` MCP
server, the `drawio` desktop CLI, or the `drawio` skill. Never hand-write the
PNG/SVG.

1. Keep the source as `<name>.drawio` in the working directory.
2. Ensure `<mxGraphModel>` has `background="#ffffff"`.
3. Export both formats into `png/`:

```bash
mkdir -p png
drawio -x -f png -e -b 40 --theme light -o "png/<name>.png" "<name>.drawio"
drawio -x -f svg -e -b 40 --theme light -o "png/<name>.svg" "<name>.drawio"
```

Do not pass `-s` (100% is the default) or `-t` (it forces transparency). Keep
`-b 40` on both formats. Add `--disable-gpu` if Electron fails to start.

4. Verify:
   - PNG corners are white and the outer border is 40 px.
   - PNG is rendered at 100%.
   - The SVG contains `background: #ffffff`.
   - Both exports embed the diagram XML (`-e`).
   - The source `.drawio` still exists in the working directory.

## Validation Checklist

The bundled validator enforces the machine-checkable subset:

- canvas background, page width, page scale, shadow, page mode
- title/subtitle presence, size, color, position
- band count, geometry, vertical rhythm, palette order, circled bilingual title
- card height/y/width/gap/centering, white fill, stroke, 15 px inline labels
- one solid edge per adjacent layer pair and its exact style
- dashed loop color, dash pattern, waypoints, badge geometry
- legend presence and style
- export files in `png/`

Manual review still covers wording, macro-level clarity, and the absence of
crossed connectors.