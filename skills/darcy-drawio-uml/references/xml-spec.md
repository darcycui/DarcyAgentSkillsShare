# DrawIO UML Class Diagram XML Spec

Extracted from `assets/CCenter UML类图.drawio` (draw.io 32.6.10). The model is
an uncompressed `<mxGraphModel>` with hand-placed cells; no ELK layout.

## Source Inventory

| Metric | Value |
|---|---|
| Page | 1, uncompressed, A4 portrait 827×1169, `gridSize=10` |
| Class/interface boxes | 12 swimlanes (4 blue classes, 4 green, 2 purple, 3 orange/yellow interfaces, 1 blue holder) |
| Rows | 173 text cells: 26 px tall, 16 px text |
| Dividers | 8 `line` cells, 8 px tall |
| Highlighted rows | 11 red rows inside classes |
| Edges | 17 orthogonal edges plus a 7-row legend |
| Background | `background="#ffffff"` on `<mxGraphModel>` (required) |

## Canvas Skeleton

```xml
<mxfile host="Electron">
  <diagram name="UML类图" id="uml-class-1">
    <mxGraphModel dx="1621" dy="1650" grid="1" gridSize="10" guides="1"
                  tooltips="1" connect="1" arrows="1" fold="1" page="1"
                  pageScale="1" pageWidth="827" pageHeight="1169"
                  math="0" shadow="0" background="#ffffff">
      <root>
        <mxCell id="0" />
        <mxCell id="1" parent="0" />
        <!-- class boxes, rows, edges, legend -->
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>
```

Keep `background="#ffffff"`. Without it the SVG export is transparent.

## Color Table

| Role | Fill | Stroke | When |
|---|---|---|---|
| Class (default) | `#dae8fc` | `#6c8ebf` | Every normal class |
| Interface | `#ffe6cc` | `#d79b00` | Top-level `<<Interface>>` |
| Nested interface | `#fff2cc` | `#d6b656` | Interface nested in a class |
| Highlight row | `#f8cecc` | `#b85450` | Emphasized attribute/method, on request |
| Highlight row (alt) | `#ffcccc` | `#36393d` | Emphasized attribute/method, on request |
| Highlight row (blue) | `#dae8fc` | `#6c8ebf` | Emphasized row inside a class (source example) |
| Category green | `#d5e8d4` | `#82b366` | Only when the user asks for category colors |
| Category purple | `#e1d5e7` | `#9673a6` | Only when the user asks for category colors |

Do not use green or purple by default. The source used them for service and
support categories, but the default style is blue for all classes.

## Typography

| Text | Rule |
|---|---|
| Class title | 16 px, `#333333`, weight 400, centered, `startSize=26` |
| Interface title | Line 1 `<<Interface>>` italic 16 px; line 2 interface name normal 16 px; `startSize=40` |
| Attribute / method row | 16 px inline on every `<font>` / `<span>`, color `#333333` |
| Row height | 26 px |
| Divider | 8 px |
| Relation label | `fontFamily=Helvetica;fontSize=11` in the edge style |
| Legend title | 16 px; legend row labels 11 px |

No `fontFamily` on class boxes or rows: draw.io falls back to Helvetica.

## Class Box

A class is one `swimlane` cell plus child rows. The title lives in the
swimlane's `value`; rows are children of the swimlane id.

### Container style (copy exactly)

```text
swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;
```

For an interface, replace `fontStyle=1` with `fontStyle=0`, `startSize=26` with
`startSize=40`, and the colors with the interface palette:

```text
swimlane;fontStyle=0;childLayout=stackLayout;horizontal=1;startSize=40;fillColor=#ffe6cc;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;strokeColor=#d79b00;
```

Nested interface uses the same string with `fillColor=#fff2cc;strokeColor=#d6b656;`.

### Row style (copy exactly)

```text
text;strokeColor=none;fillColor=none;align=left;verticalAlign=top;spacingLeft=4;spacingRight=4;overflow=hidden;rotatable=0;points=[[0,0.5],[1,0.5]];portConstraint=eastwest;whiteSpace=wrap;html=1;
```

Highlighted row: append `fillColor=#f8cecc;strokeColor=#b85450;` (or
`fillColor=#ffcccc;strokeColor=#36393d;`, or `fillColor=#dae8fc;strokeColor=#6c8ebf;`).

### Divider style (copy exactly)

```text
line;strokeWidth=1;fillColor=none;align=left;verticalAlign=middle;spacingTop=-1;spacingLeft=3;spacingRight=3;rotatable=0;labelPosition=right;points=[];portConstraint=eastwest;strokeColor=inherit;labelPerimeter=1;
```

### Geometry

| Part | Value |
|---|---|
| Box width | 360 default; 400 or 480 for long signatures |
| Class height | `26 + 26×attributes + 8 + 26×methods` |
| Interface height | `40 + 26×methods` |
| Attribute row `y` | `26 + 26×index` |
| Divider `y` | `26 + 26×attributeCount`; height 8 |
| First method `y` | `34 + 26×attributeCount` |
| Row `x` | omit (defaults to 0); width equals the box width |

Use 360 px unless a single line would wrap; then widen to 400 or 480 instead of
growing the height.

### Text formats

- Attribute: `+ name: Type`, optional default `= value`; static uses
  `<u>name</u>`.
- Method: `# method(param: Type): Return`; static uses `<u>method</u>`.
- Visibility: `+` public, `-` private, `#` protected.
- No return value: omit `: Return`, or write `: void` to match the source.
- HTML-escape `<`, `>`, `&`; a literal `"` inside the HTML payload is written
  as `&amp;quot;` in the XML attribute.

### Complete class snippet

```xml
<mxCell id="cls-person"
        value="&lt;span style=&quot;color: rgb(51, 51, 51); font-size: 16px; font-weight: 400;&quot;&gt;Person&lt;/span&gt;"
        style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;"
        vertex="1" parent="1">
  <mxGeometry x="100" y="100" width="360" height="164" as="geometry" />
</mxCell>
<mxCell id="cls-person-name"
        value="&lt;font style=&quot;font-size: 16px;&quot;&gt;- &lt;span style=&quot;color: rgb(51, 51, 51);&quot;&gt;name&lt;/span&gt;: String = &amp;quot;&amp;quot;&lt;/font&gt;"
        style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=top;spacingLeft=4;spacingRight=4;overflow=hidden;rotatable=0;points=[[0,0.5],[1,0.5]];portConstraint=eastwest;whiteSpace=wrap;html=1;"
        vertex="1" parent="cls-person">
  <mxGeometry y="26" width="360" height="26" as="geometry" />
</mxCell>
<mxCell id="cls-person-sep"
        value=""
        style="line;strokeWidth=1;fillColor=none;align=left;verticalAlign=middle;spacingTop=-1;spacingLeft=3;spacingRight=3;rotatable=0;labelPosition=right;points=[];portConstraint=eastwest;strokeColor=inherit;labelPerimeter=1;"
        vertex="1" parent="cls-person">
  <mxGeometry y="52" width="360" height="8" as="geometry" />
</mxCell>
<mxCell id="cls-person-hello"
        value="&lt;font style=&quot;font-size: 16px;&quot;&gt;+ &lt;span style=&quot;color: rgb(51, 51, 51);&quot;&gt;sayHello&lt;/span&gt;(name: String): void&lt;/font&gt;"
        style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=top;spacingLeft=4;spacingRight=4;overflow=hidden;rotatable=0;points=[[0,0.5],[1,0.5]];portConstraint=eastwest;whiteSpace=wrap;html=1;"
        vertex="1" parent="cls-person">
  <mxGeometry y="60" width="360" height="26" as="geometry" />
</mxCell>
```

Static member name: `&lt;u&gt;name&lt;/u&gt;` in the HTML payload.

### Complete interface snippet

```xml
<mxCell id="if-car"
        value="&lt;i&gt;&lt;font style=&quot;font-size: 16px;&quot;&gt;&amp;lt;&amp;lt;Interface&amp;gt;&amp;gt;&lt;/font&gt;&lt;/i&gt;&lt;div&gt;&lt;font style=&quot;font-size: 16px;&quot;&gt;ICarCCenter&lt;/font&gt;&lt;/div&gt;"
        style="swimlane;fontStyle=0;childLayout=stackLayout;horizontal=1;startSize=40;fillColor=#ffe6cc;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;strokeColor=#d79b00;"
        vertex="1" parent="1">
  <mxGeometry x="600" y="-380" width="360" height="66" as="geometry" />
</mxCell>
<mxCell id="if-car-exec"
        value="&lt;font style=&quot;font-size: 16px;&quot;&gt;+ execScript(): String&lt;/font&gt;"
        style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=top;spacingLeft=4;spacingRight=4;overflow=hidden;rotatable=0;points=[[0,0.5],[1,0.5]];portConstraint=eastwest;whiteSpace=wrap;html=1;"
        vertex="1" parent="if-car">
  <mxGeometry y="40" width="360" height="26" as="geometry" />
</mxCell>
```

Interfaces have no attribute compartment and no divider.

## Relationship Styles

Legend rows are straight edges with absolute points. Diagram edges use the
orthogonal router. Append the arrow tokens to the base string.

### Straight legend edge base

```text
html=1;rounded=0;defaultLabelBackgroundColor=page;
```

### Diagram edge base

```text
edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;html=1;defaultLabelBackgroundColor=page;strokeColor=default;align=center;verticalAlign=middle;fontFamily=Helvetica;fontSize=11;fontColor=default;labelBackgroundColor=default;
```

### Arrow tokens

| Relation | Direction | Tokens appended to the base |
|---|---|---|
| Extends (继承) | child → parent | `endArrow=block;endSize=16;endFill=0;` |
| Implementation (实现) | class → interface | `dashed=1;endArrow=block;endFill=0;endSize=12;` |
| Aggregation (聚合) | whole → part | `endArrow=diamondThin;endFill=0;endSize=24;` |
| Composition (组合) | whole → part | `endArrow=diamondThin;endFill=1;endSize=24;` |
| Association (关联) | source → target | `endArrow=open;endFill=1;endSize=12;` |
| Use (依赖) | user → used | `dashed=1;endArrow=open;endSize=12;` |
| InnerClass (内部类) | outer → nested | `startArrow=circlePlus;startFill=0;endArrow=open;endFill=0;endSize=8;` |

`startArrow` sits at the **source** end. For InnerClass the source is the outer
class, so the circle-plus touches the outer class.

### Diagram edge snippet

```xml
<mxCell id="rel-impl"
        edge="1" parent="1" source="cls-serviceimpl" target="if-car"
        style="edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;html=1;entryX=0.5;entryY=1;entryDx=0;entryDy=0;defaultLabelBackgroundColor=page;dashed=1;strokeColor=default;align=center;verticalAlign=middle;fontFamily=Helvetica;fontSize=11;fontColor=default;labelBackgroundColor=default;endArrow=block;endFill=0;endSize=12;">
  <mxGeometry relative="1" as="geometry" />
</mxCell>
```

### Ports

Use `exitX/exitY` on the source and `entryX/entryY` on the target when the
automatic route is ambiguous:

- Side to side: `exitX=1;exitY=0.5;exitDx=0;exitDy=0;entryX=0;entryY=0.5;entryDx=0;entryDy=0;`
- Bottom to top: `exitX=0.5;exitY=1;exitDx=0;exitDy=0;entryX=0.5;entryY=0;entryDx=0;entryDy=0;`
- Top to bottom: `exitX=0.5;exitY=0;exitDx=0;exitDy=0;entryX=0.5;entryY=1;entryDx=0;entryDy=0;`

Prefer 90° orthogonal routes; avoid diagonal edges. Add explicit waypoints only
when the router would cross a box.

## Legend Template

Draw the legend by default in a free area (bottom-left is the least contested).
Seven rows, 30 px apart, 160 px arrows.

| Part | Style / geometry |
|---|---|
| Title | `text;html=1;whiteSpace=wrap;strokeColor=none;fillColor=none;align=center;verticalAlign=middle;rounded=0;`; 50×30; 16 px |
| Arrow | straight edge base + relation tokens; relative geometry with `sourcePoint` / `targetPoint` |
| Label | `text;html=1;whiteSpace=wrap;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;rounded=0;fontFamily=Helvetica;fontSize=11;fontColor=default;`; 140×20 |

Row order: Use, Extends, Implementation, InnerClass, Composition, Aggregation,
Association.

```xml
<mxCell id="legend-title" value="&lt;font style=&quot;font-size: 16px;&quot;&gt;图例&lt;/font&gt;"
        style="text;html=1;whiteSpace=wrap;strokeColor=none;fillColor=none;align=center;verticalAlign=middle;rounded=0;"
        vertex="1" parent="1">
  <mxGeometry x="130" y="710" width="50" height="30" as="geometry" />
</mxCell>

<mxCell id="legend-use" edge="1" parent="1"
        style="endArrow=open;endSize=12;dashed=1;html=1;rounded=0;defaultLabelBackgroundColor=page;">
  <mxGeometry relative="1" width="160" as="geometry">
    <mxPoint x="130" y="760" as="sourcePoint" />
    <mxPoint x="290" y="760" as="targetPoint" />
  </mxGeometry>
</mxCell>
<mxCell id="legend-use-label" value="Use"
        style="text;html=1;whiteSpace=wrap;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;rounded=0;fontFamily=Helvetica;fontSize=11;fontColor=default;"
        vertex="1" parent="1">
  <mxGeometry x="300" y="750" width="140" height="20" as="geometry" />
</mxCell>
```

Repeat the edge + label pair for each relation, increasing `y` by 30 per row.
Do **not** attach all legend labels to one edge: the source does this with
relative offsets, which makes labels fragile and easy to move off their rows.

## Layout Rules

- Hand-place boxes; do not set `postLayout` or ELK.
- Columns 500–550 px apart; at least 80 px vertical clearance between boxes.
- Keep related classes in the same column; interfaces above the implementing
  class.
- Align box left edges within a column.
- Place the legend at least 60 px below the lowest box and 100 px right of the
  leftmost box, or in any empty rectangle that does not touch an edge.
- Keep all coordinates on the 10 px grid.

## Validation Contract

`scripts/validate_uml.py` enforces:

1. `<mxGraphModel background="#ffffff">`.
2. Every class swimlane uses `startSize=26` and the default blue palette.
3. Every interface title contains `<<Interface>>`, uses `startSize=40`, and the
   orange palette; nested interfaces may use yellow.
4. Rows are 26 px tall, use the row style, and carry 16 px text.
5. Dividers are 8 px `line` cells with `strokeColor=inherit`.
6. Every edge matches one of the seven arrow signatures.
7. Edge `source` / `target` resolve to existing cells (legend edges with
   absolute points are exempt).
8. `--strict` rejects the optional green/purple category colors.

## Export Contract

Keep `<name>.drawio` in the working directory; export both formats into `png/`:

```bash
mkdir -p png
drawio -x -f png -e -b 40 --theme light -o "png/<name>.png" "<name>.drawio"
drawio -x -f svg -e -b 40 --theme light -o "png/<name>.svg" "<name>.drawio"
```

- 100% is the default; never pass `-s`.
- Never pass `-t` (it forces a transparent background).
- Both formats keep `-b 40`.
- Export names are `<name>.png` / `<name>.svg`; `.drawio` must not appear in an
  export filename.
- Verify PNG corners are white, the 40 px margin is intact, and the SVG root
  reports `background: #ffffff`.
- If drawio aborts with SIGILL or a GPU cache error, retry with
  `ELECTRON_DISABLE_GPU=1 LIBGL_ALWAYS_SOFTWARE=1 drawio …`.
