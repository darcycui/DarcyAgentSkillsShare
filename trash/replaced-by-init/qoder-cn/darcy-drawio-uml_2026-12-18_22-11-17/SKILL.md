---
name: darcy-drawio-uml
description: Create or edit native draw.io UML class diagrams in the CCenter UML类图.drawio style: blue swimlane classes, orange AIDL interfaces, yellow nested interfaces, 26 px rows with 16 px text, 8 px compartment dividers, hollow/filled triangles and diamonds, dashed use edges, and a 7-row relationship legend. Use for UML 类图, class diagram, drawio class diagram, 接口, 继承, 实现, 聚合, 组合, 关联, 依赖, 内部类, or matching CCenter UML类图. Keep the .drawio source and export PNG plus SVG into png/ with 40 px border, white background, and 100% scale; export names must not contain .drawio.
---

# DrawIO UML Class Diagram (Native XML)

## Overview

Encode the formats extracted from `assets/CCenter UML类图.drawio` as native
draw.io XML. The diagram is built from hand-placed `swimlane` class boxes with
child text rows, not the `umlClass` stencil. This gives exact control over
compartment heights, divider lines, typography, and arrow geometry.

Core rules:

- Class = one `swimlane` container + child `text` rows + a `line` divider.
- Interface = a `swimlane` titled `<<Interface>>` with methods only.
- Default colors: class blue, interface orange, nested interface yellow.
- Seven relationship signatures; draw the legend by default.
- Author an uncompressed `<mxGraphModel>` with `background="#ffffff"`.

## Tooling Requirement

Draw and export only through a draw.io capability: the `drawio_local` MCP
server, the `drawio` desktop CLI, or the `drawio` skill. Author native
`.drawio` XML and render it with draw.io. Mermaid is allowed only when the
draw.io CLI converts it to `.drawio`. Do not hand-write SVG/PNG or substitute
Graphviz, PlantUML, or a text-only description. If no draw.io capability is
available, stop and ask the user instead of producing a non-draw.io artifact.

## When to Use

Use this skill when:

- The user asks for a UML 类图, class diagram, 接口图, 继承/实现/聚合/组合/关联/依赖,
  or asks to match `CCenter UML类图.drawio`.
- Exact box widths, 16 px rows, compartment dividers, or arrow shapes matter.
- The diagram must be delivered as an editable `.drawio` plus PNG and SVG.

Do not use it for sequence diagrams (`darcy-drawio-sequence`), flowcharts
(`darcy-drawio-flowchart`), layered architecture diagrams
(`darcy-drawio-architecture-diagram`), or generic diagrams that do not need this
style.

## Quick Reference

| Element | Key style | Geometry |
|---|---|---|
| Class | `swimlane;fontStyle=1;…;startSize=26;fillColor=#dae8fc;strokeColor=#6c8ebf;` | width 360 (400/480 if long); height `26 + 26×attrs + 8 + 26×methods` |
| Interface | `swimlane;fontStyle=0;…;startSize=40;fillColor=#ffe6cc;strokeColor=#d79b00;` | width 360; height `40 + 26×methods` |
| Nested interface | same as interface, `fillColor=#fff2cc;strokeColor=#d6b656;` | same |
| Attribute/method row | `text;strokeColor=none;fillColor=none;align=left;verticalAlign=top;spacingLeft=4;…` | height 26; starts at `y=26` (`y=40` in interfaces) |
| Divider | `line;strokeWidth=1;…;strokeColor=inherit;labelPerimeter=1;` | height 8 |
| Highlight row | row style + `fillColor=#f8cecc;strokeColor=#b85450;` | height 26 |
| Relation edge | `edgeStyle=orthogonalEdgeStyle;…;fontFamily=Helvetica;fontSize=11;` + arrow tokens | ports optional |
| Legend | straight edges with absolute points + 11 px labels | 7 rows, 30 px apart |
| Canvas | `background="#ffffff"`, `gridSize=10` | hand-placed |

## Text Rules

### Class

Three compartments, in order:

1. Class name, e.g. `Person`.
2. Attributes: `name: String = ""` — `name:Type`, default optional.
3. Methods: `sayHello(name: String): void` — `method(params): Return`.

Visibility: `+` public, `-` private, `#` protected. Static attribute or method
names use `<u>name</u>`.

### Interface

1. `<<Interface>>` on the first line (italic), interface name on the second.
2. Methods only, same visibility and static rules. No attribute compartment and
   no divider.

No return value: omit `: Return` or write `: void` to match the sample.

### Relationships

| Relation | Direction | Arrow tokens |
|---|---|---|
| Extends (继承) | child → parent | `endArrow=block;endSize=16;endFill=0;` solid |
| Implementation (实现) | class → interface | `dashed=1;endArrow=block;endFill=0;endSize=12;` |
| Aggregation (聚合) | whole → part | `endArrow=diamondThin;endFill=0;endSize=24;` solid, hollow diamond |
| Composition (组合) | whole → part | `endArrow=diamondThin;endFill=1;endSize=24;` solid, filled diamond |
| Association (关联) | source → target | `endArrow=open;endFill=1;endSize=12;` solid |
| Use (依赖) | user → used | `dashed=1;endArrow=open;endSize=12;` |
| InnerClass (内部类) | outer → nested | `startArrow=circlePlus;startFill=0;endArrow=open;endFill=0;endSize=8;` |

Use is not containment: the user needs the other object to do work, but does not
own it. Aggregation/Composition point from the whole to the part.

## Workflow

1. **Confirm draw.io tooling and inventory.** Ensure `drawio_local` MCP, the
   `drawio` CLI, or the `drawio` skill is available. If editing an existing
   file, run `python3 scripts/dump_uml_styles.py <file.drawio>` first.
2. **Model the domain.** List classes, interfaces, attributes, methods, and
   relationships. Extract signatures from source code when available; do not
   invent members the user did not ask for.
3. **Plan the layout.** Place interfaces above their implementers, keep related
   classes in the same column, and reserve a free area for the legend.
4. **Write the canvas.** Use the skeleton in `references/xml-spec.md`; keep
   `background="#ffffff"`, root cells `0` and `1`, and unique ids.
5. **Add class boxes.** One swimlane per class/interface, title in `value`,
   child rows with `parent` = the box id. Add the 8 px divider between the
   attribute and method compartments. Compute the height with the formula.
6. **Add relationships.** Use the orthogonal edge base plus the arrow tokens.
   Add `exitX/exitY` and `entryX/entryY` when the automatic route is ambiguous.
   Keep edges on layer `1`.
7. **Add the legend.** Seven rows (Use, Extends, Implementation, InnerClass,
   Composition, Aggregation, Association) with separate 11 px text labels.
   Never hang all labels on one edge.
8. **Validate.** Run `python3 scripts/validate_uml.py <file.drawio>` and fix
   every error. Use `--strict` when the default palette must be exact.
9. **Render and export.** Open the diagram through `drawio_local`
   (`open_drawio_xml` with the `<mxGraphModel>` content) or the `drawio` skill.
   Keep `<name>.drawio` in the working directory and export both formats:

   ```bash
   mkdir -p png
   drawio -x -f png -e -b 40 --theme light -o "png/<name>.png" "<name>.drawio"
   drawio -x -f svg -e -b 40 --theme light -o "png/<name>.svg" "<name>.drawio"
   ```

   Never put `.drawio` in an export filename. Do not pass `-s` (100% is the
   default) or `-t` (it forces transparency). Keep `-b 40` on both formats.
10. **Verify the render.** Check that PNG corners are white, the 40 px margin is
    intact, the SVG root reports `background: #ffffff`, titles are centered,
    rows are evenly spaced, and every arrowhead matches its relation. Fix the
    XML and re-export; never post-process the PNG/SVG.

## Style Tokens

Copy exactly, including the trailing semicolon.

```text
swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;
swimlane;fontStyle=0;childLayout=stackLayout;horizontal=1;startSize=40;fillColor=#ffe6cc;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;strokeColor=#d79b00;
swimlane;fontStyle=0;childLayout=stackLayout;horizontal=1;startSize=40;fillColor=#fff2cc;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;strokeColor=#d6b656;
text;strokeColor=none;fillColor=none;align=left;verticalAlign=top;spacingLeft=4;spacingRight=4;overflow=hidden;rotatable=0;points=[[0,0.5],[1,0.5]];portConstraint=eastwest;whiteSpace=wrap;html=1;
line;strokeWidth=1;fillColor=none;align=left;verticalAlign=middle;spacingTop=-1;spacingLeft=3;spacingRight=3;rotatable=0;labelPosition=right;points=[];portConstraint=eastwest;strokeColor=inherit;labelPerimeter=1;
edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;html=1;defaultLabelBackgroundColor=page;strokeColor=default;align=center;verticalAlign=middle;fontFamily=Helvetica;fontSize=11;fontColor=default;labelBackgroundColor=default;
```

## Typography

| Text | Rule |
|---|---|
| Class title | 16 px, `#333333`, weight 400, centered |
| Interface title | `<<Interface>>` italic 16 px + name normal 16 px, two lines |
| Row | 16 px inline on every `<font>` / `<span>`; color `#333333` |
| Relation label | Helvetica 11 px via the edge style |
| Legend | title 16 px; row labels 11 px |
| HTML | Set `html=1`; escape `<` as `&lt;`, `"` as `&quot;` in the XML attribute |

The title must repeat the inline font size; a swimlane `fontStyle=1` alone is not
enough because the HTML payload overrides the weight.

## Layout Rules

- Hand-place boxes; never use ELK or auto-layout on class diagrams.
- Columns 500–550 px apart; at least 80 px vertical clearance.
- Default width 360 px; widen to 400 or 480 for long signatures instead of
  letting rows wrap.
- Align left edges within a column and keep coordinates on the 10 px grid.
- Reserve an empty rectangle at least 310×240 px for the legend, 60 px below the
  lowest box.
- Route edges around boxes; add explicit ports rather than accepting a diagonal.

## Common Mistakes

| Mistake | Correct approach |
|---|---|
| Using the `umlClass` stencil | `swimlane` + text rows + `line` divider |
| One HTML table for all compartments | Separate child cells with exact heights |
| Class `startSize=40` | 26 for classes; 40 only for interfaces |
| Interface without `<<Interface>>` | First title line, italic, double-escaped |
| Green/purple class colors by default | Blue `#dae8fc/#6c8ebf`; category colors only on request |
| Missing divider | 8 px `line` at `y = 26 + 26×attrs` |
| Row text at default font size | 16 px inline on every row |
| Static member without underline | `<u>name</u>` in the HTML payload |
| `endFill=1` on inheritance/implementation | `endFill=0` (hollow triangle) |
| Filled diamond for aggregation | `endFill=0`; composition uses `endFill=1` |
| Solid line for use/implementation | Add `dashed=1` |
| InnerClass arrow drawn outward | Outer class is the source; `startArrow=circlePlus` |
| All legend labels attached to one edge | One label cell per row |
| Legend labels at default 16 px | 11 px Helvetica |
| Missing `background="#ffffff"` | SVG exports transparent |
| Passing `-s` or `-t` | Omit both; 100% is default and `-t` forces transparency |
| Export named `<name>.drawio.png` | `png/<name>.png` and `png/<name>.svg` |
| Only one export format | Always both PNG and SVG with `-b 40` |

## Reference Files

- `references/xml-spec.md` — canvas skeleton, exact style strings, complete
  class/interface/relation snippets, geometry formulas, legend template, color
  and typography tables, validation and export contract.
- `scripts/dump_uml_styles.py` — inventory classes, interfaces, rows, dividers,
  highlights, relations, colors, sizes, and fonts; supports compressed diagrams
  and `--json`.
- `scripts/validate_uml.py` — check the white background, box structure,
  palettes, row heights, 16 px text, dividers, seven relation signatures, and
  edge endpoints; `--strict` rejects category colors.
- `assets/CCenter UML类图.drawio` — the source example.
- `assets/png/CCenter UML类图.png` / `.svg` — its 40 px, white-background
  exports.
