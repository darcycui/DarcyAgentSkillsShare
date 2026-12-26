# Layout and composition

Minimal does not mean flat. Hierarchy comes from size, weight, space, and surface, not from
boxes and decoration. Use these moves before adding anything.

## Build hierarchy in four steps

1. **One focal point per screen.** The single thing the user came for (a balance, a track, a
   draft). Give it the largest type or the strongest surface.
2. **One primary action.** Filled button or FAB. Everything else is tonal, outlined, or text.
3. **Group by proximity.** Related items sit closer (8 to 12dp) than unrelated groups (24 to 32dp).
   If you need a divider to separate groups, the spacing is probably too even.
4. **Rhythm.** Alternate dense and loose areas. A page of identical 16dp gaps reads as a form.

## Alternatives to "a card per item"

| Instead of | Use |
|---|---|
| A card around every list row | Plain rows with a hairline divider inset from the leading edge |
| A card around a section | A tonal container (`surfaceContainerLow`) with one radius, rows inside |
| Boxes for key facts | A large figure with a small label above it, no box |
| Stacked cards for settings | Grouped rows under a short section label |
| Chips everywhere | Text with a small colored dot, or a tag only for state that changes |

Cards are right when an item stands alone, is draggable, or opens something heavier.

## Scale contrast

Make the biggest text at least 3x the body size on screens that have a focal figure or title.
Timid scales (16, 18, 20) are the most common cause of "flat". Pair a large display size with
small, quiet labels.

## Alignment

Pick one strong leading edge and hold it. Left-align titles and body; right-align figures that
compare (money, counts). Do not center long text. Center only a single short element (empty state,
splash).

## Density

| Density | Row height | Margin | Use when |
|---|---|---|---|
| airy | 64 to 72dp | 24dp | Few items, reading, calm moods |
| balanced | 52 to 60dp | 16 to 20dp | Most consumer screens |
| dense | 44 to 52dp | 16dp | Lists of records, tools, tablets |

Never go below 48dp for a touch target, even in dense layouts: pad the hit area.

## Surfaces and depth

Prefer tonal elevation (`surfaceContainer*` levels) to shadows. Use at most three levels per
screen: background, container, a highlighted surface. One shadow style app-wide, if any.

## Emphasis without color

Weight, size, case, and position carry emphasis. Use the accent for meaning (selected, primary,
live), not decoration. If removing every accent color leaves a screen with no hierarchy, fix the
hierarchy.

## Empty, loading, and error states

- Empty: one plain sentence of what is missing and one action. No illustration needed; if one is
  used, draw it with the app's own shapes and palette, no emoji.
- Loading: skeleton blocks in the shape of the content, not a lone spinner, once the layout is known.
- Error: say what failed and what the user can do. Keep the retry button where the content was.

## Adaptive layouts

Compact (under 600dp): single column. Medium and expanded: cap reading width at about 600dp,
use a list-detail or two-pane layout when there is a natural master-detail. Do not stretch a phone
layout across a tablet. Test with font scale 1.3 and a 360dp width.

## Screen-level checks

- Cover the accent color with your hand. Is the hierarchy still readable?
- Squint. Do you see one focal point?
- Count boxes (cards, borders, chips). Remove half and see what breaks.
- Do any two adjacent gaps match when they should not?
