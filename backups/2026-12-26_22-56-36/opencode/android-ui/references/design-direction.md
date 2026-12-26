# Design direction

A screen looks "stiff" when every decision was the default one: stock Material colors, one
type size ramp, equal 16dp padding, one card per row, no signature. A direction is a small
bundle of decisions made once, written down, and applied everywhere.

## The bundle

| Decision | Question it answers |
|---|---|
| Palette | Which hue, which neutral temperature, light-first or dark-first? |
| Type pairing and scale | Which display face, which text face, how steep is the scale? |
| Shape | Sharp, soft, or mixed? Where does the radius change? |
| Density | Airy, balanced, or dense? Row height, margins |
| Motion | Springy, crisp, or still? What gives feedback? |
| Layout traits | Alignment edge, grouping, how hierarchy is built |
| Signature move | One repeated detail a user would recognize with the logo hidden |

## Built-in directions

`python3 scripts/scaffold_theme.py --list` prints them. Each ships a default palette that is
not purple, blue, or green.

| Direction | Feels like | Good for |
|---|---|---|
| editorial-quiet | A printed page: serif display, hairline rules, wide margins | Reading, journaling, content apps |
| ledger-utility | A well-kept ledger: dense, aligned, tabular figures, tag-style status | Finance, tools, admin, lists of records |
| soft-tactile | Warm and physical: rounded forms, layered tonal surfaces, springy presses | Consumer, habit, family, wellness |
| poster-bold | Big type, one color block per screen, hard edges | Media, events, creative, short flows |
| night-instrument | Dark-first control panel: mono readouts, hairline outlines, one warm light | Devices, monitoring, developer tools |
| paper-notebook | A used notebook: serif text, warm paper, marker emphasis | Notes, study, planning |

## Choosing one

1. Read the product, not the mood board. A banking-style app in poster-bold feels wrong; a
   habit tracker in ledger-utility feels cold.
2. If the user supplied a screenshot or brand colors, keep their palette and choose the
   direction for everything else (type, shape, density, motion).
3. If two fit, show both in two sentences each and let the user pick. Do not blend them: a
   direction works because its parts agree.
4. If nothing fits, copy the closest and change one thing on purpose (palette or typeface),
   not three.

## Applying it

```
python3 scripts/palette.py pick --mood warm,calm
python3 scripts/scaffold_theme.py --direction soft-tactile --package com.app \
    --out app/src/main/java/com/app/ui/theme --brief DESIGN.md --write
```

The scaffold writes `Color.kt`, `Theme.kt`, `Type.kt`, `Shape.kt`, `Spacing.kt`, `Motion.kt` and
`DESIGN.md`. It refuses to write if a contrast check fails, and never overwrites without `--force`.
Review the diff before committing.

Then screens read tokens only: `MaterialTheme.colorScheme.*`, `MaterialTheme.typography.*`,
`MaterialTheme.shapes.*`, `Space.*`, `Motion.*`, `MaterialTheme.status.*`.

## The signature move

Pick one and repeat it. Examples: a short rule plus label above each section; figures aligned on
the decimal in a mono face; one oversized word bleeding off the edge; a press scale with a haptic
tick; a marker highlight on selected text. One signature in ten places beats ten signatures in one.

## What not to do

- Do not mix directions across screens of one app.
- Do not add a second accent to "liven it up". Add contrast in size, weight, and surface instead.
- Do not copy the direction names into the UI.
- Do not ship the generator output untouched when the user has existing brand assets.

## Record it

Write the choice into `DESIGN.md` (see `design-brief-template.md`). A later session that reads
it will stay on-direction instead of drifting to defaults.
