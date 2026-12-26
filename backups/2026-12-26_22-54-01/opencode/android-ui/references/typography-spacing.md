# Typography, spacing, shape, elevation

## Type: pick a pairing, then a scale

The default Roboto ramp at 16sp is the main reason screens look interchangeable. Choose a pairing
with intent (the directions list one each) and set a scale with real contrast.

| Direction | Display | Text | Mono |
|---|---|---|---|
| editorial-quiet | Fraunces | Instrument Sans | none |
| ledger-utility | IBM Plex Sans | IBM Plex Sans | IBM Plex Mono |
| soft-tactile | Bricolage Grotesque | Figtree | none |
| poster-bold | Archivo | Hanken Grotesk | none |
| night-instrument | JetBrains Mono (readouts) | Instrument Sans | JetBrains Mono |
| paper-notebook | Young Serif | Literata | none |

`scaffold_theme.py` generates `Type.kt` with system fallbacks (compiles with no extra files). With
`--fonts google` it generates downloadable Google Fonts code; that needs the
`androidx.compose.ui:ui-text-google-fonts` dependency and the certificate array resource, so ask
the user before adding it. Bundled font files in `res/font` are the offline alternative.

### Scale

Choose a base size and a ratio, then keep to the roles in `MaterialTheme.typography`.

| Feel | Base | Ratio |
|---|---|---|
| Calm, reading | 16 to 17sp | 1.20 |
| Balanced | 16sp | 1.25 |
| Bold, poster | 16sp | 1.33 to 1.5 |

Display sizes are capped (72, 64, 56sp) so they survive font scaling. Test at font scale 1.3.

### Rules

- Two weights per screen. Hierarchy from size first, weight second.
- Numbers that align (money, counts, times) use tabular figures (`fontFeatureSettings = "tnum"`).
- Line height 1.4 to 1.55 for body, 1.1 to 1.25 for display.
- Letter spacing: slightly negative on large display, slightly positive on small caps labels only.
- No all-caps for long text. No `fontSize = 17.sp` in screens: change the theme.
- `sp` for text, `dp` for distances.

## Spacing (multiples of 4dp)

| Token | Value | Use |
|---|---|---|
| `Space.xs` | 4dp | Icon to label, tight lines |
| `Space.sm` | 8dp | Inside a component |
| `Space.md` | 12dp | Row padding, related items |
| `Space.lg` | 16dp | Screen margin, small groups |
| `Space.xl` | 24dp | Between sections |
| `Space.xxl` | 32dp | Major breaks |

Density changes these values per direction (airy, balanced, dense). Inside a group the gap is smaller
than between groups; if every gap is equal the hierarchy disappears. Touch targets are 48dp minimum.

## Shape

One shape language per app, written as three radii (small, medium, large) in `Shape.kt`.

| Language | Radii | Directions |
|---|---|---|
| Sharp | 0 to 4dp | poster-bold, night-instrument, ledger-utility |
| Soft | 12 to 24dp | soft-tactile |
| Mixed | small on controls, larger on containers | editorial-quiet, paper-notebook |

The same large radius on every element is a template tell (linter `RADIUS_UNIFORM`). Nested shapes
use the outer radius minus the padding.

## Elevation

Prefer tonal surfaces to shadows. At most three levels per screen. One shadow recipe app-wide if
shadows are used at all. No stacked, colored, or glowing shadows unless the direction calls for it.

## Icons

Material Symbols or vector drawables, one style (outlined or rounded, not mixed), one stroke weight,
24dp with 48dp hit area. An icon appears only when it carries meaning or an action. No emoji.
