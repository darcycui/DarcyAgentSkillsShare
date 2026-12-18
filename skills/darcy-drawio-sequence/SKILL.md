---
name: darcy-drawio-sequence
description: Use when creating or editing native draw.io UML sequence diagrams with Actor/Object lifelines, activation bars, normal or self messages, sequence numbers, notes, or alt combined fragments, especially when matching the CarCCenterManager test-sequence.drawio style. 触发词：drawio 时序图、UML 时序图、生命线、激活条、自关联消息、组合片段、alt。
---

# DrawIO Sequence Diagram (Native XML)

## Overview

This skill encodes the native draw.io UML sequence format extracted from
`test-sequence.drawio`. Mermaid is useful for a quick skeleton, but when exact
colors, spacing, activation alignment, or self-message geometry matter, edit the
`.drawio` XML directly and use this spec.

Core mental model:

- A participant is a `shape=umlLifeline` cell with `container=1`; the lifeline is part of that cell.
- An activation is a 10 px child cell of a participant (`parent=<participant id>`), not a standalone shape.
- A message is an edge on layer `1`; its endpoints attach to an activation cell when the participant is active, otherwise to the participant cell.
- A self-message is an explicit three-segment path (`edgeStyle=none`) plus a separate label cell and number circle.
- An `alt` fragment is a `shape=umlFrame` container with child condition labels and a child divider.

## When to Use

Use this skill when:

- The user asks for a `.drawio` sequence diagram, or asks to match `test-sequence.drawio`.
- The diagram needs Actor/Object headers, solid purple lifelines, activation bars, normal/dashed-return/self messages, sequence-number circles, notes, or `alt` fragments.
- Precise alignment between messages, activation bars, labels, and frames matters.

Do not use this skill for flowcharts, class diagrams, or generic draw.io work —
use the general `drawio` skill. Do not use ELK auto-layout on a sequence
diagram; it destroys the manual activation/message geometry.

## Quick Reference

| Element | Key style | Geometry rule |
|---|---|---|
| Actor | `shape=umlLifeline;participant=seqActorStick;size=90;fillColor=#ffe6cc;strokeColor=#d79b00` | `x=0`, width `150`, height enough; label at bottom |
| Object | `shape=umlLifeline;size=65;fillColor=#f5f5f5;strokeColor=#666666;rounded=1;arcSize=6` | width = text width + 20 px (10 px each side) |
| Lifeline | `lifelineColor=light-dark(#9370DB,#cccccc);lifelineDashed=0;lifelineMirror=1` | part of the participant cell |
| Activation | `perimeter=orthogonalPerimeter;targetShapes=umlLifeline;fillColor=#fff2cc;strokeColor=#d6b656` | 10 px wide; child of participant; `x = width/2 - 5` |
| Normal message | `edgeStyle=sequenceEdgeStyle;endArrow=block;endSize=9;strokeWidth=1.5` | attach to activation left/right edge; add a midpoint waypoint |
| Return message | normal style + `dashed=1;fixDash=1;dashPattern=3 3` | same endpoints as a normal message |
| Self-message | `edgeStyle=none;endArrow=block;endFill=1` | `source=target=activation`; 3-segment path to the right |
| Alt fragment | `shape=umlFrame;dashed=1;fixDash=1;dashPattern=2 2;pointerEvents=0;dropTarget=0` | frame + child divider + two condition labels |
| Number circle | `ellipse;aspect=fixed;fillColor=light-dark(#333333,#cccccc);fontSize=12` | 20 × 20; normal message: sender center − 10 |
| Note (optional) | plain rectangle, `html=1` | blue `#dae8fc/#6c8ebf` or yellow `light-dark(#fff5ad,#2a2a2a)` |

Known behavior: `lifelineMirror=1` also renders a mirrored participant header at
the bottom of the lifeline in the current draw.io version. The example includes
it; keep it unless the user explicitly wants a single top header.

## Workflow

1. **Read the existing file** if one exists. Run
   `python3 scripts/dump_sequence_styles.py <file.drawio>` to inventory
   participants, activations, messages, frames, notes, and number circles.
2. **Lay out participants.** Use font size 16 and
   `Trebuchet MS,Verdana,Arial,sans-serif`. Width = measured text width + 20 px;
   the actor is 150 px. Keep at least ~200 px between lifeline centers.
   Use `y=0` and a height that covers all messages (the example uses 1950/1975).
3. **Create participant UserObjects.** Use the exact styles in
   `references/xml-spec.md`. The child `mxCell` has no `id`; the surrounding
   `UserObject` supplies the id and label.
4. **Add activation bars** as child cells with `parent` = the participant
   UserObject id. The example serializes them as root-level `mxCell`s (not
   nested inside the `UserObject` markup). Use width `10`,
   `x = round(participant.width / 2 - 5)`, plus explicit `y` and `height`.
   Record each activation id; messages attach to it.
5. **Add messages** on layer `1`. Attach to the activation cell when that
   participant is active at that moment; otherwise attach to the participant
   UserObject id. Normal messages use `edgeStyle=sequenceEdgeStyle` and one
   midpoint `Array` waypoint. Returns add `dashed=1;fixDash=1;dashPattern=3 3`.
6. **Add self-messages.** Start and end at the activation's right edge, add two
   waypoints at `right + 141`, and place the label in a separate text cell to
   the right and the number circle to the left.
7. **Add the alt frame** after the branch content. Use `shape=umlFrame`; add
   condition text cells and a `shape=line` divider as children of the frame
   UserObject. The frame label (`alt`) lives on the `UserObject`, not the child.
8. **Add sequence numbers and optional notes** on layer `1`.
9. **Validate.** Run
   `python3 scripts/validate_sequence.py <file.drawio>` and resolve every error.
10. **Export both formats with a 40 px border and a white background into
    `png/`.** Save both the source `.drawio` and the finished sequence-diagram
    `<file>.drawio` in the current working directory; only the exports go into
    `png/`. Add `background="#ffffff"` to the `<mxGraphModel>` element before
    exporting; without it the SVG stays transparent. Then:
    ```bash
    mkdir -p png
    drawio -x -f png -e -b 40 --theme light -o png/<file>.png <file>.drawio
    drawio -x -f svg -e -b 40 --theme light -o png/<file>.svg <file>.drawio
    ```
    Name the exports `<file>.png` and `<file>.svg`; never include `.drawio` in
    the export filename (wrong: `<file>.drawio.png`). Keep `-b 40` on both
    formats. Do not add `-s`: it scales the border too. Do
    not add `-t`: it forces a transparent background. `--theme light` makes the
    white background deterministic. Verify the PNG corners are white and the
    SVG root reports `background: #ffffff`, then visually check header padding,
    activation alignment, self-message clearance, frame labels, and the 40 px
    margin in both exports.

## Geometry Rules (critical)

- Activation geometry is **relative to its participant**. Message edge geometry
  is **absolute** (parent `1`). Mixing the two is the most common misalignment.
- `activation_abs_left = participant.x + activation.x`;
  `activation_abs_right = activation_abs_left + 10`.
- Normal message from a left participant to a right participant:
  source = sender's activation right edge (or lifeline center), target =
  receiver's activation left edge (or lifeline center). Reverse the sides when
  sending right-to-left.
- Self-message: `sourcePoint=(activation_right, y1)`,
  `targetPoint=(activation_right, y2)`, waypoints
  `(activation_right + 141, y1)` and `(activation_right + 141, y2)`.
  Label x = `activation_right + 8`, y = `y1 - label_height - 8`.
  Number circle x = `activation_left - 27`, y = `y1 - 10`.
- Normal message number circle: x = sender center − 10, y = message y − 10.
- The `alt` frame's condition labels and divider are children of the frame id;
  the frame label `alt` is the `UserObject` label.

## Style Defaults

| Token | Value |
|---|---|
| Lifeline / frame stroke | `light-dark(#9370DB,#cccccc)` |
| Message ink | `light-dark(#333333,#cccccc)` |
| Frame fill | `light-dark(#ECECFF,#1f2020)` |
| Actor | fill `#ffe6cc`, stroke `#d79b00` |
| Object | fill `#f5f5f5`, stroke `#666666`, text `#333333` |
| Activation | fill `#fff2cc`, stroke `#d6b656` |
| Number circle | fill `light-dark(#333333,#cccccc)`, text `light-dark(#FFFFFF,#333333)` |
| Note blue | fill `#dae8fc`, stroke `#6c8ebf` |
| Note yellow | fill `light-dark(#fff5ad,#2a2a2a)`, stroke `light-dark(#aaaa33,#cccccc)` |

The earlier red activation variant (`fillColor=#b85450;strokeColor=#b85450`) is
documented in `references/xml-spec.md`; use it only when the user asks for red.

## Common Mistakes

| Mistake | Correct approach |
|---|---|
| `shape=umlActor` plus a separate dashed lifeline | One `shape=umlLifeline;participant=seqActorStick` cell |
| Plain object header + separate lifeline edge | `shape=umlLifeline` with `container=1;lifelineMirror=1` |
| Activation as a standalone rectangle | Child `mxCell` of the participant |
| Activation 12 px | 10 px wide |
| `edgeStyle=orthogonalEdgeStyle` for self-messages | `edgeStyle=none` + explicit source/target/Array points |
| Self-message label on the edge | Separate text cell to the right; number circle to the left |
| Plain rectangle + polygon tab for `alt` | `shape=umlFrame` + child divider/condition labels |
| White `labelBackgroundColor` on messages | `labelBackgroundColor=none` |
| `#b85450` activation by habit | Current default is `#fff2cc/#d6b656`; red only on request |
| Using `shape=note` | Current notes are plain rectangles |
| Forgetting `pointerEvents=0;dropTarget=0` on the frame | Add both |
| Mixing relative activation and absolute message coordinates | Use the formulas above |
| Saving either the source or the sequence `.drawio` into `png/`, exporting only one format, a transparent background, or different borders per format | Keep both `.drawio` files in the current directory; export PNG and SVG into `png/`, both with `-b 40 --theme light` and `background="#ffffff"` on the model |
| Export named `<file>.drawio.png` or `<file>.drawio.svg` | Name exports `<file>.png` and `<file>.svg`; never put `.drawio` in an export filename |

## Reference Files

- `references/xml-spec.md` — exact style strings, complete XML snippets, current
  example inventory, color table, and extraction notes.
- `scripts/dump_sequence_styles.py` — inventory an existing `.drawio`.
- `scripts/validate_sequence.py` — check structural and style invariants.
- `assets/test-sequence.drawio`, `test-sequence.png`, and `test-sequence.svg` — the source
  example and its 40 px, white-background exports.
