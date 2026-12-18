# DrawIO Flowchart XML Spec

Extracted from `assets/test.drawio` (draw.io 32.6.10). All coordinates are
absolute on layer `1`; edges use the orthogonal router with no waypoints.

## Source Inventory

| Metric | Value |
|---|---|
| Pages | 1, uncompressed `<mxGraphModel>` |
| Vertices | 24: 2 start/end, 18 process, 1 decision, 2 branch labels, 1 phase label |
| Edges | 21 orthogonal, no labels, no waypoints |
| Model | `gridSize=10`, `page=1`, `pageScale=1`, `pageWidth=827`, `pageHeight=1169`, `shadow=0` |
| Column center | `x = 815` |
| Background | `background="#ffffff"` (required for white SVG) |

## Canvas Skeleton

```xml
<mxfile host="Electron">
  <diagram name="流程图" id="flowchart-1">
    <mxGraphModel dx="1638" dy="1372" grid="1" gridSize="10" guides="1"
                  tooltips="1" connect="1" arrows="1" fold="1" page="1"
                  pageScale="1" pageWidth="827" pageHeight="1169"
                  math="0" shadow="0" background="#ffffff">
      <root>
        <mxCell id="0" />
        <mxCell id="1" parent="0" />
        <!-- vertices and edges -->
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>
```

Keep `background="#ffffff"` on `<mxGraphModel>`. Without it the PNG export is
white but the SVG export stays transparent.

## Style Tokens

Copy these strings exactly, including the trailing semicolon.

| Element | Style |
|---|---|
| Start/end | `ellipse;whiteSpace=wrap;html=1;shapeInside=1;fillColor=#f5f5f5;fontColor=#333333;strokeColor=#666666;` |
| Process (default) | `rounded=1;whiteSpace=wrap;html=1;roundedPerimeter=1;fillColor=#f5f5f5;fontColor=#333333;strokeColor=#666666;` |
| Process (blue) | `rounded=1;whiteSpace=wrap;html=1;roundedPerimeter=1;fillColor=#dae8fc;strokeColor=#6c8ebf;` |
| Process (green) | `rounded=1;whiteSpace=wrap;html=1;roundedPerimeter=1;fillColor=#d5e8d4;strokeColor=#82b366;` |
| Process (red) | `rounded=1;whiteSpace=wrap;html=1;roundedPerimeter=1;fillColor=#f8cecc;strokeColor=#b85450;` |
| Process (yellow) | `rounded=1;whiteSpace=wrap;html=1;roundedPerimeter=1;fillColor=#fff2cc;strokeColor=#d6b656;` |
| Decision | `rhombus;whiteSpace=wrap;html=1;shapeInside=1;` |
| Input/output | `shape=parallelogram;perimeter=parallelogramPerimeter;whiteSpace=wrap;html=1;fixedSize=1;size=20;fillColor=#f5f5f5;fontColor=#333333;strokeColor=#666666;` |
| Flow edge | `edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;html=1;defaultLabelBackgroundColor=page;` |
| Branch label | `text;html=1;whiteSpace=wrap;strokeColor=none;fillColor=none;align=center;verticalAlign=middle;rounded=0;fontFamily=Helvetica;fontSize=12;fontColor=default;gradientColor=none;` |
| Phase label | `text;html=1;whiteSpace=wrap;strokeColor=#b85450;fillColor=#f8cecc;align=center;verticalAlign=middle;rounded=0;` |

The process palettes deliberately omit `fontColor`; draw.io then uses the
default `#333333`. Add `fontColor=#333333` only if a renderer needs it.

## Complete Cell Snippets

Start/end:

```xml
<mxCell id="start"
        value="&lt;font style=&quot;font-size: 16px;&quot;&gt;开始&lt;/font&gt;"
        style="ellipse;whiteSpace=wrap;html=1;shapeInside=1;fillColor=#f5f5f5;fontColor=#333333;strokeColor=#666666;"
        vertex="1" parent="1">
  <mxGeometry x="755" y="140" width="120" height="80" as="geometry" />
</mxCell>
```

Process, two lines:

```xml
<mxCell id="p1"
        value="&lt;span style=&quot;font-size: 16px;&quot;&gt;CarCCenterManager#getInstance&lt;/span&gt;&lt;div&gt;&lt;span style=&quot;font-size: 16px;&quot;&gt;创建计算中心管理类&lt;/span&gt;&lt;/div&gt;"
        style="rounded=1;whiteSpace=wrap;html=1;roundedPerimeter=1;fillColor=#f5f5f5;fontColor=#333333;strokeColor=#666666;"
        vertex="1" parent="1">
  <mxGeometry x="640" y="250" width="350" height="50" as="geometry" />
</mxCell>
```

Decision:

```xml
<mxCell id="d1"
        value="&lt;font style=&quot;font-size: 16px;&quot;&gt;绑定成功？&lt;/font&gt;"
        style="rhombus;whiteSpace=wrap;html=1;shapeInside=1;"
        vertex="1" parent="1">
  <mxGeometry x="722.5" y="970" width="185" height="150" as="geometry" />
</mxCell>
```

Input/output (derived from the neutral palette; test.drawio has no instance):

```xml
<mxCell id="io1"
        value="&lt;span style=&quot;font-size: 16px;&quot;&gt;读取配置&lt;/span&gt;"
        style="shape=parallelogram;perimeter=parallelogramPerimeter;whiteSpace=wrap;html=1;fixedSize=1;size=20;fillColor=#f5f5f5;fontColor=#333333;strokeColor=#666666;"
        vertex="1" parent="1">
  <mxGeometry x="695" y="300" width="240" height="60" as="geometry" />
</mxCell>
```

Flow edge, automatic routing:

```xml
<mxCell id="e1" edge="1" parent="1" source="start" target="p1"
        style="edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;html=1;defaultLabelBackgroundColor=page;">
  <mxGeometry relative="1" as="geometry" />
</mxCell>
```

Flow edge with explicit ports (side branch or loop-back):

```xml
<mxCell id="e-loop" edge="1" parent="1" source="p-side" target="p-main"
        style="edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;html=1;exitX=0.5;exitY=1;exitDx=0;exitDy=0;entryX=1;entryY=0.5;entryDx=0;entryDy=0;defaultLabelBackgroundColor=page;">
  <mxGeometry relative="1" as="geometry" />
</mxCell>
```

Branch label:

```xml
<mxCell id="lbl-yes" value="Yes"
        style="text;html=1;whiteSpace=wrap;strokeColor=none;fillColor=none;align=center;verticalAlign=middle;rounded=0;fontFamily=Helvetica;fontSize=12;fontColor=default;gradientColor=none;"
        vertex="1" parent="1">
  <mxGeometry x="830" y="1100" width="60" height="30" as="geometry" />
</mxCell>
```

Phase label:

```xml
<mxCell id="phase-1"
        value="&lt;font style=&quot;font-size: 16px;&quot;&gt;客户端 初始化&lt;/font&gt;"
        style="text;html=1;whiteSpace=wrap;strokeColor=#b85450;fillColor=#f8cecc;align=center;verticalAlign=middle;rounded=0;"
        vertex="1" parent="1">
  <mxGeometry x="440" y="165" width="185" height="30" as="geometry" />
</mxCell>
```

## Colors

| Role | Fill | Stroke | Text |
|---|---|---|---|
| Base start/end, process, I/O | `#f5f5f5` | `#666666` | `#333333` |
| Blue emphasis | `#dae8fc` | `#6c8ebf` | default `#333333` |
| Green emphasis | `#d5e8d4` | `#82b366` | default `#333333` |
| Red emphasis | `#f8cecc` | `#b85450` | default `#333333` |
| Yellow emphasis | `#fff2cc` | `#d6b656` | default `#333333` |
| Decision | default white | default black | default `#333333` |
| Branch label | none | none | default `#333333` |
| Phase label | `#f8cecc` | `#b85450` | default `#333333` |
| Flow edge | — | default black, width 1 | — |

## Geometry

| Element | Width | Height | Notes |
|---|---|---|---|
| Start/end | 120 | 80 | `x = center - 60` |
| Process | 350 | 50, 68, 80, 98 | 50 for 1–2 lines, then +18 per line |
| Decision | 185 | 150 | `x = center - 92.5`; leave 60 px above and below |
| Input/output | 240 | 60 (68 at 3 lines) | `x = center - 120` |
| Branch label | 60 | 30 | 12 px text, no fill or stroke |
| Phase label | 185 | 30 | right edge 15 px left of the process column |

Vertical spacing:

- Use 30–40 px between consecutive boxes.
- Use 60 px before and after a decision diamond.
- Keep every main shape on the same center x. In the example the center is 815:
  start `x=755`, process `x=640`, decision `x=722.5`, I/O `x=695`.

Branches:

- Continue the `Yes` path straight down from the diamond; place the label just
  below the bottom vertex.
- Send the `No` path to the right; place the label just right of the right
  vertex. The example side lane is 490 px to the right (`x=1130`).
- Route a side path back with explicit ports, e.g.
  `exitX=0.5;exitY=1;entryX=1;entryY=0.5`.
- Do not attach branch text to the edge. Use a separate 12 px text cell.

## Typography

- Body text: 16 px applied inline on each HTML span or font element:
  `<span style="font-size: 16px;">…</span>`.
- Multi-line labels: one `<div>` per line, repeat the span in every line.
- Set `html=1` on every vertex; otherwise the inline font is ignored.
- Branch labels: `fontFamily=Helvetica;fontSize=12`.
- Phase labels: 16 px inline, same as body text.

## Export Contract

Render and export only through a draw.io capability: the `drawio_local` MCP
server, the `drawio` desktop CLI, or the `drawio` skill. Do not hand-build
SVG/PNG or substitute another renderer.

1. Keep the source as `<name>.drawio` in the working directory.
2. Ensure `<mxGraphModel>` has `background="#ffffff"`.
3. Export both formats into `png/`:

```bash
mkdir -p png
drawio -x -f png -e -b 40 --theme light -o "png/<name>.png" "<name>.drawio"
drawio -x -f svg -e -b 40 --theme light -o "png/<name>.svg" "<name>.drawio"
```

4. Verify:
   - PNG corners are white and the border is 40 px.
   - The PNG is rendered at 100% (do not pass `-s`).
   - The SVG root contains `background: #ffffff`.
   - Both exports contain the embedded diagram XML (`-e`).

## Extraction Notes

- test.drawio serializes 18 process boxes and 21 edges; the process colors are
  semantic emphasis, not shape types.
- The decision cell omits `fillColor` and `strokeColor`, so it renders as the
  default white diamond with a black border.
- Branch labels (`Yes`/`No`) are `text` cells, not edge labels.
- Edge styles differ only by `entryX/entryY` and `exitX/exitY`; the base
  orthogonal style is shared by all 21 edges.