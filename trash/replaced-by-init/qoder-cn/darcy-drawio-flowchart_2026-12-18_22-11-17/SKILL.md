---
name: darcy-drawio-flowchart
description: Create or edit native draw.io flowcharts matching the test.drawio style, with grey ellipse start/end nodes, rounded 350 px process boxes, white 185x150 rhombus decisions and Yes/No labels, neutral parallelogram input/output, 16 px body text, 12 px branch labels, and orthogonal black arrows. Use for 流程图, drawio flowchart, 开始结束, 判断分支, 输入输出, 流程箭头, or matching test.drawio. Keep the .drawio source and export PNG plus SVG into png/ with a 40 px border, white background, and 100% scale.
---

# DrawIO Flowchart (Native XML)

## Overview

Encode the formats extracted from `assets/test.drawio` (24 vertices, 21 edges)
as native draw.io XML. Mermaid is fine for a quick skeleton, but it does not
reproduce these exact sizes, colors, fonts, or orthogonal routing.

Core rules:

- Author an uncompressed `<mxGraphModel>` with `background="#ffffff"`.
- Use the five shapes below with fixed sizes and the shared orthogonal edge style.
- Put body text at 16 px inline in HTML, branch labels at 12 px in the style.
- Keep the `.drawio` file in the working directory; export only into `png/`.

## Tooling Requirement

Draw every diagram through a draw.io capability: the `drawio_local` MCP server,
the `drawio` desktop CLI, or the `drawio` skill. Author native `.drawio` XML and
render/export with draw.io. Mermaid is allowed only when the draw.io CLI converts
it to `.drawio`. Do not hand-write SVG/PNG or substitute Graphviz, another
renderer, or a text-only description. If no draw.io capability is available,
stop and ask the user instead of producing a non-draw.io artifact.

## When to Use

Use this skill when:

- The user asks for a draw.io flowchart, 流程图, 流程箭头, 开始/结束, 判断/是/否,
  输入/输出, or asks to match `test.drawio`.
- Exact shape sizes, grey/blue/green/red/yellow palettes, or orthogonal routing
  matter.

Do not use it for sequence diagrams (use `darcy-drawio-sequence`), class or
architecture diagrams, or generic diagrams that do not need this style.

## Quick Reference

| Role | Shape / style | Size |
|---|---|---|
| 开始/结束 | `ellipse`, grey `#f5f5f5` / `#666666` | 120×80 |
| 处理步骤 | `rounded=1;roundedPerimeter=1`, grey | 350×50 / 68 / 80 / 98 |
| 判断 | `rhombus;shapeInside=1`, default white / black | 185×150 |
| 输入/输出 | `shape=parallelogram;perimeter=parallelogramPerimeter;fixedSize=1;size=20`, grey | 240×60 / 68 |
| 分支标签 | `text`, no fill, no stroke, Helvetica 12 px | 60×30 |
| 阶段标签 | `text`, `#f8cecc` / `#b85450` | 185×30 |
| 流向箭头 | `edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1`, default black block | — |

## Style Tokens

Copy exactly, including the trailing semicolon:

```text
ellipse;whiteSpace=wrap;html=1;shapeInside=1;fillColor=#f5f5f5;fontColor=#333333;strokeColor=#666666;
rounded=1;whiteSpace=wrap;html=1;roundedPerimeter=1;fillColor=#f5f5f5;fontColor=#333333;strokeColor=#666666;
rhombus;whiteSpace=wrap;html=1;shapeInside=1;
shape=parallelogram;perimeter=parallelogramPerimeter;whiteSpace=wrap;html=1;fixedSize=1;size=20;fillColor=#f5f5f5;fontColor=#333333;strokeColor=#666666;
edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;html=1;defaultLabelBackgroundColor=page;
text;html=1;whiteSpace=wrap;strokeColor=none;fillColor=none;align=center;verticalAlign=middle;rounded=0;fontFamily=Helvetica;fontSize=12;fontColor=default;gradientColor=none;
text;html=1;whiteSpace=wrap;strokeColor=#b85450;fillColor=#f8cecc;align=center;verticalAlign=middle;rounded=0;
```

Process emphasis palettes (fill/stroke): blue `#dae8fc/#6c8ebf`, green
`#d5e8d4/#82b366`, red `#f8cecc/#b85450`, yellow `#fff2cc/#d6b656`. Use them on
process boxes only, and only to highlight a special step.

## Workflow

1. **Confirm draw.io tooling and inventory.** Ensure the `drawio_local` MCP
   server, `drawio` CLI, or `drawio` skill is available; all drawing and export
   must go through it. If none is available, stop and ask the user. Then run
   `python3 scripts/dump_flowchart_styles.py <file.drawio>` to list kinds,
   sizes, style signatures, fonts, and edge routes before editing.
2. **Plan the flow.** Lay it out top-to-bottom in one centered column. Continue
   the `Yes` branch downward, send `No` to the right, and rejoin with an
   explicit port edge.
3. **Write the canvas.** Use the skeleton in `references/xml-spec.md`; keep
   `background="#ffffff"`, root cells `0` and `1`, and unique ids.
4. **Add vertices.** Apply the exact styles and sizes above. Put 16 px on every
   HTML span and one `<div>` per extra line. Center every main shape on the same
   x coordinate.
5. **Add edges** on layer `1`. Omit waypoints for a straight vertical edge. Add
   `exitX/exitY` and `entryX/entryY` for side branches and loop-backs.
6. **Add labels.** Use separate `text` cells for Yes/No, and phase labels left of
   the column. Never put branch text on the edge itself.
7. **Validate.** Run `python3 scripts/validate_flowchart.py <file.drawio>` and
   resolve every error. Review warnings; use `--strict` when the style must match
   exactly.
8. **Export.** Keep `<name>.drawio` in the working directory and write both
   formats into `png/`:

   ```bash
   mkdir -p png
   drawio -x -f png -e -b 40 --theme light -o "png/<name>.png" "<name>.drawio"
   drawio -x -f svg -e -b 40 --theme light -o "png/<name>.svg" "<name>.drawio"
   ```

   Name the exports `<name>.png` and `<name>.svg`; never include `.drawio` in
   an export filename. `background="#ffffff"` is mandatory for a white SVG. Do
   not pass `-s` (100% is the default) or `-t` (it forces transparency). Keep
   `-b 40` on both formats.
9. **Verify the render.** Open the `.drawio` through the draw.io MCP
   (`open_drawio_xml`) or the `drawio` skill. Check that PNG corners are white,
   the border is 40 px, and the SVG root reports `background: #ffffff`. Open
   both exports and check the diamond clearance, branch labels, and arrow entry
   points.

## Layout Rules

- Use a single center line. In the example the center is `x=815`: start
  `x=755`, process `x=640`, decision `x=722.5`, I/O `x=695`.
- Keep 30–40 px between consecutive boxes and 60 px on both sides of a decision.
- Size process boxes by line count: 50 px for 1–2 lines, 68 for 3, 80 for 4,
  98 for 5.
- Give the decision 185×150; smaller diamonds clip 16 px Chinese text.
- Put the phase label with its right edge 15 px left of the process column
  (example `x=440`, width 185).
- Place each branch label next to its outgoing edge: `Yes` below the bottom
  vertex, `No` right of the right vertex, with 10–20 px clearance.
- Side branches may use a lane 490 px to the right. Loop back with
  `exitX=0.5;exitY=1;entryX=1;entryY=0.5`.

## Typography

| Text | Rule |
|---|---|
| Body / shape label | 16 px inline: `<span style="font-size: 16px;">…</span>` |
| Multi-line | One `<div>` per line, repeat the 16 px span |
| Branch label | Style `fontFamily=Helvetica;fontSize=12` |
| Phase label | 16 px inline |
| HTML | Set `html=1` on every vertex; escaped `&lt;` / `&quot;` in XML attributes |

## Common Mistakes

| Mistake | Correct approach |
|---|---|
| Hand-writing SVG/PNG or using a non-draw.io renderer | Use drawio MCP/CLI/skill and export with the CLI |
| Exporting Mermaid and expecting this style | Author native XML with the tokens above |
| Missing `background="#ffffff"` | SVG exports transparent |
| Adding `-s` or `-t` | Omit both; 100% is default and `-t` forces transparency |
| Plain rectangle for a process | `rounded=1;roundedPerimeter=1` |
| Small diamond | 185×150 |
| Branch text attached to the edge | Separate 12 px `text` cell |
| White edge-label background | `defaultLabelBackgroundColor=page` |
| Font size only in the shape style | 16 px inline on each HTML span |
| Auto-routing a side or loop-back edge | Explicit `exitX/exitY` and `entryX/entryY` |
| Saving exports beside the source | Keep the `.drawio` source; put both exports in `png/` |
| Exporting only PNG or only SVG | Export both with `-b 40 --theme light` |
| Delivering XML that draw.io never opened | Open it with MCP `open_drawio_xml`, the `drawio` skill, or a CLI export first |
| Export named `<name>.drawio.png` or `<name>.drawio.svg` | Name exports `png/<name>.png` and `png/<name>.svg`; never put `.drawio` in an export filename |

## Reference Files

- `references/xml-spec.md` — full canvas skeleton, exact style strings, complete
  cell snippets, color table, geometry, export contract.
- `scripts/dump_flowchart_styles.py` — inventory kinds, sizes, styles, fonts,
  edge routes; supports compressed diagrams and `--json`.
- `scripts/validate_flowchart.py` — check shapes, sizes, palettes, fonts, edges,
  connectivity, and the white background.
- `assets/test.drawio` — the extracted example; `assets/png/` holds its 40 px,
  white-background PNG and SVG exports.