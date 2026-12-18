---
name: darcy-drawio-architecture-diagram
description: Create or edit native draw.io layered architecture diagrams matching the CCenter架构图.drawio style, with a 1560 px white canvas, colored swimlane bands, white rounded module cards with bold 15 px names and colored subtitles, solid orthogonal layer arrows, a red dashed result-callback loop, badge and legend. Use for 架构图, 分层架构, 画架构图, 生成架构图, drawio architecture diagram, system layers, service modules, third-party and cloud symbols, or matching CCenter架构图. Keep the .drawio source in the working directory and export PNG plus SVG into png/ at 100% scale with a 40 px border and white background.
---

# DrawIO Layered Architecture Diagram (Native XML)

## Overview

Encode the format extracted from `assets/CCenter架构图.drawio` (27 vertices,
5 edges) as native draw.io XML: a title and subtitle, five full-width swimlane
bands, white module cards inside each band, solid layer-to-layer arrows, one
red dashed result-callback loop with a badge, and a one-line legend.

Core rules:

- Author an uncompressed `<mxGraphModel>` with `background="#ffffff"`.
- Keep the page 1560 px wide; every band is 1240 px wide at `x=40`.
- Use the fixed palette order and the exact card, arrow, badge, and legend
  styles below.
- Render every string at 15 px inline in HTML; keep the style `fontSize` token
  for draw.io's editor only.
- Keep the `.drawio` file in the working directory; export only into `png/`.

## Tooling Requirement

Draw every diagram through a draw.io capability: the `drawio_local` MCP server,
the `drawio` desktop CLI, or the `drawio` skill. Author native `.drawio` XML and
render/export with draw.io. Do not hand-write SVG/PNG or substitute Graphviz,
Mermaid output, or another renderer. If no draw.io capability is available,
stop and ask the user instead of producing a non-draw.io artifact.

## When to Use

Use this skill when:

- The user asks for a 架构图, 分层架构, 系统分层图, 模块架构图, or asks to match
  `CCenter架构图.drawio`.
- The diagram needs layer bands, module cards, dependency arrows, third-party
  or cloud symbols, or a result-callback loop.
- Exact palette, geometry, typography, and export settings matter.

Do not use it for flowcharts (use `darcy-drawio-flowchart`), sequence diagrams
(use `darcy-drawio-sequence`), or free-form mind maps.

## Design Rules

- 分层分模块: one horizontal band per layer, modules as cards inside their band.
- 经典三层 (接入-服务-数据/基础设施) or 多层进阶 (接入-协议-服务-运行时-平台).
- 模块拆分按功能划分, one card per service/module; nest submodules when needed.
- 符号统一: band = layer, rounded white card = service/module, ellipse =
  third-party, cloud = cloud platform, arrow = dependency/data flow.
- 线条简洁: one solid arrow per adjacent layer pair, top-down; one dashed loop
  for the return path. No crossing arrows, no edge labels longer than 12 chars.
- 宏观视角, 易于讲解: short titles, one-line subtitles, legend for special marks.

## Quick Reference

| Role | Shape / style | Size |
|---|---|---|
| 标题 | `text`, 26 px bold `#1f2d3d` | (40,10,1240,36) |
| 副标题 | `text`, 15 px inline `#78909c` | (40,54,1240,24) |
| 分层带 | `swimlane;startSize=36;rounded=1;arcSize=2;strokeWidth=2;container=1`, 16 px bold | 1240×120 |
| 模块卡片 | `rounded=1;arcSize=8;fillColor=#ffffff;strokeWidth=1.5`, 15 px inline | flexible width×52 |
| 层间箭头 | `edgeStyle=orthogonalEdgeStyle;rounded=0;strokeColor=#546e7a;strokeWidth=2` | top center → bottom center |
| 结果回调 | same + `rounded=1;dashed=1;dashPattern=8 6;strokeColor=#b85450` | right-side loop |
| 标注徽章 | `text`, `#f8cecc` / `#b85450`, 15 px inline | 131×28 |
| 图例 | `text`, 12 px `#90a4ae` | 1000×24 |
| 第三方 | `ellipse`, `#fff2cc` / `#d6b656`, 15 px inline | 180×80 |
| 云平台 | `shape=cloud`, `#dae8fc` / `#6c8ebf`, 15 px inline | 220×110 |

## Style Tokens

Copy exactly, including the trailing semicolon.

```text
text;html=1;strokeColor=none;fillColor=none;align=center;verticalAlign=middle;whiteSpace=wrap;rounded=0;fontSize=26;fontStyle=1;fontColor=#1f2d3d;
text;html=1;strokeColor=none;fillColor=none;align=center;verticalAlign=middle;whiteSpace=wrap;rounded=0;fontSize=13;fontColor=#78909c;
swimlane;html=1;startSize=36;fillColor=<bandFill>;strokeColor=<bandStroke>;strokeWidth=2;rounded=1;arcSize=2;fontSize=16;fontStyle=1;align=left;spacingLeft=18;verticalAlign=middle;container=1;collapsible=0;
rounded=1;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=<boxStroke>;strokeWidth=1.5;arcSize=8;fontSize=14;fontColor=<boxText>;
edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#546e7a;strokeWidth=2;endArrow=block;endFill=1;exitX=0.5;exitY=1;exitDx=0;exitDy=0;entryX=0.5;entryY=0;entryDx=0;entryDy=0;labelBackgroundColor=#ffffff;fontSize=12;fontColor=#455a64;
text;html=1;strokeColor=#b85450;fillColor=#f8cecc;align=center;verticalAlign=middle;whiteSpace=wrap;rounded=0;fontSize=13;
text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;whiteSpace=wrap;rounded=0;fontSize=12;fontColor=#90a4ae;
```

Dashed loop style: take the solid edge style, change `rounded=1`, add
`dashed=1;dashPattern=8 6;`, change `strokeColor=#b85450`, add
`fillColor=#f8cecc;`, and use `exitX=1;exitY=0.5;entryX=1;entryY=0.5;` with
`exitDx=0;exitDy=0;entryDx=0;entryDy=0;`.

## Palette Order

Non-bottom bands cycle blue → orange → green → purple; the bottom band is
always grey. Cards take their stroke and text colors from the band fill.

| Band fill / stroke | Card stroke | Card name | Card subtitle |
|---|---|---|---|
| `#dae8fc` / `#6c8ebf` | `#1976d2` | `#0d47a1` | `#5c6bc0` |
| `#ffe6cc` / `#d79b00` | `#f57c00` | `#e65100` | `#b26a00` |
| `#d5e8d4` / `#82b366` | `#43a047` | `#1b5e20` | `#4c8c4a` |
| `#e1d5e7` / `#9673a6` | `#7e57c2` | `#4527a0` | `#6a5aa0` |
| `#eceff1` / `#455a64` | `#607d8b` | `#263238` | `#607d8b` |

Add `fontColor=#263238` to the grey band style. Do not tint card fills; every
card is white.

## Workflow

1. **Confirm tooling and inventory.** Ensure the `drawio_local` MCP server,
   `drawio` CLI, or `drawio` skill is available. If none is available, stop and
   ask the user. When editing an existing file, run
   `python3 scripts/dump_architecture_styles.py <file.drawio>` to list kinds,
   sizes, styles, and edges.
2. **Plan the layers and modules.** Pick 3–5 layers (a 5-layer stack works for
   most systems), assign one band per layer, and place 2–6 functional modules
   per band. Keep the story top-down: user/access → contract → service →
   runtime → platform.
3. **Write the canvas.** Use the skeleton in `references/xml-spec.md`; keep
   `background="#ffffff"`, `pageWidth=1560`, `pageHeight=max(1000, last band
   bottom + 76)`, `pageScale=1`, `page=0`, `grid=0`, `shadow=0`, and root
   cells `0` and `1`. Use unique ids.
4. **Add the title, subtitle, and bands.** Title at y=10, subtitle at y=54,
   first band at y=100, then `y += 176`. Every band: `x=40`, `w=1240`,
   `h=120`. Title text follows `① 接入层　Access Layer` (circled number, space,
   Chinese, ideographic space, English).
5. **Add module cards.** Height 52 at y=50, or two rows at y=50 and y=126.
   Center each row inside the band with the width/gap table below. Every label
   is `<font style="font-size: 15px;"><b>名称</b><br><font color="<subtitle
   color>">一句话说明</font></font>`.
6. **Add arrows.** One solid arrow between each adjacent band pair, with a
   short label: 调用 AIDL 接口 / 绑定服务 · 跨进程调用 / 调度运行时能力 /
   依赖平台封装. Add a dashed loop only when data or results flow back up, and
   put `结果回调` in a badge beside the loop.
7. **Add the legend.** Required when the diagram uses a dashed loop or
   extension symbols. One 12 px line at `x=40`, `y = last band bottom + 20`,
   width 1000. It must explain 实线 and 虚线.
8. **Validate.** Run
   `python3 scripts/validate_architecture.py <file.drawio> --strict --exports
   png` and resolve every error and warning.
9. **Export.** Keep `<name>.drawio` in the working directory and write both
   formats into `png/`:

   ```bash
   mkdir -p png
   drawio -x -f png -e -b 40 --theme light -o "png/<name>.png" "<name>.drawio"
   drawio -x -f svg -e -b 40 --theme light -o "png/<name>.svg" "<name>.drawio"
   ```

   Name the exports `<name>.png` and `<name>.svg`; never include `.drawio` in
   an export filename. Do not pass `-s` (100% is the default) or `-t` (it
   forces transparency).
10. **Verify the render.** Re-read the validation output, confirm PNG corners
    are white, the border is 40 px, and the SVG root declares `background:
    #ffffff`. Open the PNG or the diagram through draw.io before reporting done.

## Card Widths

Card height is 52; the row is centered in the 1240 px band.

| Cards in row | Width | Gap | First x |
|---|---|---|---|
| 1 | 400 | — | 420 |
| 2 | 400 | 80 | 180 |
| 3 | 340 | 50 | 60 |
| 4 | 270 | 40 | 95 |
| 5 | 212 | 30 | 30 |
| 6 | 178 | 24 | 26 |

Formula: `total = n*w + (n-1)*gap`, `x0 = (1240 - total)/2`. For 7+ modules,
use two rows of at most 6 cards (y=50 and y=126) and set the band height to
192.

## Layer Content Pattern

| Layer | Typical modules |
|---|---|
| 接入层 | SDK managers, plugin managers, client entry points |
| 协议层 | AIDL interfaces, models, error codes, protocol definitions |
| 服务层 | Service lifecycle, dispatcher, session or connection manager |
| 运行时能力层 | Containers, script/plugin runtimes, ability handlers, power/state managers |
| 平台与基础设施层 | Platform managers, storage, telemetry, logging, thread pools |

Scale to 3 layers by merging: 接入 → 服务 → 数据/基础设施. Keep the palette
order: blue, orange, then grey bottom.

## Arrows and Feedback

- Solid arrows run top-down only, from `exitX=0.5;exitY=1` to
  `entryX=0.5;entryY=0`; labels stay at 12 characters or fewer.
- The dashed loop runs bottom-up on the right: `exitX=1;exitY=0.5` →
  `entryX=1;entryY=0.5`, two waypoints at `x=1400` on the two band centers,
  `dashPattern=8 6`, `#b85450`, arrowhead `block`, `fillColor=#f8cecc`.
- The badge is 131×28 at `x=1408`, vertically centered on the loop
  (`y = (sourceCenter + targetCenter)/2 - 12`).
- Do not attach labels to edges; use separate text cells. Do not draw upward
  solid arrows.

## Extension Conventions

The example does not contain these; when needed, keep them inside the card
zone and add them to the legend.

- **Third-party**: ellipse 180×80, `#fff2cc` / `#d6b656`, 15 px inline label.
- **Cloud platform**: `shape=cloud` 220×110, `#dae8fc` / `#6c8ebf`, 15 px
  inline label.
- **Nested submodules**: a `swimlane;startSize=26;dashed=1;fillColor=#ffffff`
  container, height 76 at y=44, inside a band; increase that band's height to
  160 and list the children as 12 px text rows or small white cards.
- **More than six modules**: two rows at y=50 / y=126, band height 192.
- **Data flow vs dependency**: keep dependency arrows solid `#546e7a`; use the
  red dashed style only for the result-callback loop. If both exist, say so in
  the legend.

## Validation

`scripts/validate_architecture.py` checks the canvas size and background,
title/subtitle geometry, band rhythm/palette/titles, card sizes/gaps/colors and
15 px inline labels, solid arrows, the dashed loop and its badge, the legend,
page height, and (with `--exports`) PNG/SVG size, white corners, and SVG
background. Use `--strict` to treat warnings as errors. Exit codes: 0 = clean,
1 = errors, 2 = parse failure.

## Common Mistakes

| Mistake | Correct approach |
|---|---|
| Hand-writing SVG/PNG or using a non-draw.io renderer | Use drawio MCP/CLI/skill and export with the CLI |
| Missing `background="#ffffff"` | SVG exports transparent |
| Bands not full width | `x=40`, `width=1240` on every band |
| Uneven layer distances | `y = 100 + 176*i` |
| Tinted or gradient cards | White fill, colored stroke only |
| 14/12 px module text | 15 px inline on every HTML span |
| Subtitle without its color | `<font color="<palette subtitle>">` |
| Branch/arrow labels on the edge | Separate text cell or short edge label |
| Upward solid arrow | Use the dashed result-callback loop |
| Legend missing | Add it whenever dashed loops or extension symbols appear |
| Exporting only PNG or only SVG | Export both with `-b 40 --theme light` |
| `-s` or `-t` in the export | Omit both; 100% is default and `-t` forces transparency |
| Delivering XML that draw.io never opened | Validate, export, and open the PNG first |
| Export named `<name>.drawio.png` or `<name>.drawio.svg` | Name exports `png/<name>.png` and `png/<name>.svg`; never put `.drawio` in an export filename |

## Reference Files

- `references/xml-spec.md` — full canvas skeleton, exact style strings,
  complete cell snippets, palette and geometry tables, extension rules, export
  contract, validation checklist.
- `scripts/dump_architecture_styles.py` — inventory kinds, sizes, styles,
  colors, fonts, edges; supports compressed diagrams and `--json`.
- `scripts/validate_architecture.py` — strict format check plus optional export
  verification.
- `assets/CCenter架构图.drawio` — the extracted example; `assets/png/` holds
  its 40 px, white-background PNG and SVG exports.