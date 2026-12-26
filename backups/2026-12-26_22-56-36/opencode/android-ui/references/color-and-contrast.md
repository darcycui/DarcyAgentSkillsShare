# Color and contrast

Goal: a palette that feels chosen, not defaulted, and passes contrast in light and dark.

## Why the usual picks look generic

Generic output keeps landing on indigo, violet, blue, teal, or green on a white or near-black
background. That is the template look. The tools here steer away from those families unless the
user brings them. A brand that is blue stays blue: the rule is "do not default to it", not "never use it".

## Order of decisions

1. **Does the user have colors?** Brand, logo, screenshot, existing `Color.kt`. If yes, keep the
   accent and validate it (`validate_tokens.py`). Do not replace it.
2. **If not, choose a mood, then a palette.**
   ```
   python3 scripts/palette.py list
   python3 scripts/palette.py pick --mood warm,calm
   python3 scripts/palette.py pick --mood night,technical --dark-first
   python3 scripts/palette.py make --archetype clay-sand --format table
   ```
   `pick` skips the over-used families (blue, indigo, purple, green, teal, cyan) by default;
   `--avoid none` lifts that. Present two or three candidates with a hex and one sentence each.
3. **Neutrals carry the design.** Tinted neutrals (warm paper, cool graphite) make a palette feel
   deliberate. Do not use pure `#000000` or `#FFFFFF` as the main surfaces.
4. **One accent, used for meaning.** Primary action, selected state, one key figure. Not for
   decoration. Status colors (success, warning, info, error) are separate tokens and appear only
   when a state needs them.
5. **Generate, verify, write.**
   ```
   python3 scripts/scaffold_theme.py --direction soft-tactile --write --package com.app --out <theme dir>
   ```
   It writes a full Material 3 scheme (needs Material3 1.2.0 or newer for the `surfaceContainer*`
   roles) and a `StatusColors` set reachable as `MaterialTheme.status`.

## Archetypes

`palette.py list` prints all of them with hue family, accent, and moods. Highlights: vermilion-paper,
oxblood-bone, ochre-graphite, clay-sand, rose-ash, saffron-charcoal, citrus-slate, copper-night,
mulberry-linen, mono-orange, lemon-ink, lime-graphite. Families marked with `*` in the list are the
over-used ones and are opt-in.

## Making a restrained palette look rich

Restraint fails when everything is the same temperature and lightness. Add depth with:

- 3 to 4 neutral surface levels (background, container low, container, container high).
- A text hierarchy of 3 steps (primary, secondary, disabled), not one gray.
- One strong dark or one strong light moment per screen (a header block, a hero figure).
- Contrast of size and weight before contrast of hue.
- A second tone from the same family for the tertiary role, not a new hue.
- Real content: photos, album art, and user data bring color for free. Keep chrome quiet around them.

## Contrast rules

- Body text 4.5:1 against its background; large text (18sp regular or 14sp bold) and functional
  icons or component boundaries 3:1 (WCAG 2.2).
- Check every pair in both schemes, including `onPrimary` on `primary`, text on each container
  level, disabled text if it conveys information, and text over images (use a scrim).
- Do not signal state by color alone: add an icon, label, or shape.
- `python3 scripts/contrast.py "#1A1A1A" "#F6F1E9"` for a single pair.

## Dark scheme

Design dark deliberately: surfaces are tinted dark neutrals (not `#000000` unless OLED-first),
the accent is lighter and slightly less saturated than in light, and elevation is shown by lighter
surface levels. Check with the display at low brightness.

## Brand colors the user provides

```
python3 scripts/validate_tokens.py "#B2543A" --bg-light "#F7F2EA" --bg-dark "#14100D"
python3 scripts/validate_tokens.py "#B2543A" --package com.app --out <theme dir> --write
```

The accent keeps its hue and chroma; only lightness moves when contrast demands it. The script
prints failing pairs with a suggested value and writes files only when every pair passes.

## In code

Screens never contain `Color(0xFF...)`. They read `MaterialTheme.colorScheme.*` or
`MaterialTheme.status.*`. Dynamic color (Material You) is a product decision: ask before enabling
it, because it replaces the palette you just chose.

## Lint

`lint_ui.py` flags template palettes (`Purple80`, `#6200EE`), common AI accents (`AI_DEFAULT_ACCENT`),
and hard-coded colors in screens. Suppress with `// ui-ignore: RULE reason` only when the user chose it.
