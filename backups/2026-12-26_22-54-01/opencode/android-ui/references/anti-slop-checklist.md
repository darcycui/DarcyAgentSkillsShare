# Anti-slop checklist (final self-review)

Run `python3 scripts/lint_ui.py <project>` first, then read this list against the actual screens.
Mark each item pass, fail, or not applicable. Fix fails before reporting.

## A. Looks templated

| Sign | Fix |
|---|---|
| Purple, indigo, or blue accent chosen by default; green success as the only other color | Pick from `palette.py pick`, or keep the user's brand |
| Material "baseline" colors (`Purple80`, `#6200EE`) left in `Color.kt` | Replace with a generated or brand palette |
| Purple-to-blue or any decorative gradient | Solid tonal surface |
| Default Roboto at 16sp for everything | A pairing and a scale from the direction |
| Same large corner radius on every element | One shape language, three radii |
| A card around every row or section | Rows with hairlines, one tonal container per group |
| Colored circle icon at the start of every row | Icons only where they add meaning |
| Chips, badges, or tags with no purpose | Remove or turn into plain text |
| Every button primary | One primary per screen, the rest tonal or text |
| Equal spacing everywhere | Group spacing smaller than section spacing |
| Centered text blocks | Left edge, one alignment line |

## B. Content and copy

| Sign | Fix |
|---|---|
| Marketing headlines ("Welcome to the new experience") | Name the thing: "Settings", "Inbox" |
| Fake data that looks real | Neutral placeholders marked as placeholders |
| Emoji or symbol characters as icons | Vector icons or nothing |
| Exclamation marks and filler adjectives | Plain, short sentences |
| Empty state with an illustration and a slogan | One sentence and one action |

## C. Stiff, flat, or unfinished

| Sign | Fix |
|---|---|
| No focal point | One element is the largest, strongest thing on the screen |
| No scale contrast | Display size 3x body on screens with a hero or title |
| One neutral for everything | 3 to 4 surface levels, 3 text levels |
| No feedback on touch | Press state, spring or ripple, selection animation |
| Value changes cross-fade | Tick or slide for numbers |
| No loading shape | Skeleton in the content shape |
| Direction not recorded | `DESIGN.md` exists and screens follow it |

## D. Accessibility and robustness

- Contrast 4.5:1 text, 3:1 large text and components, both schemes.
- Touch targets 48dp. Content intact at font scale 1.3 and width 360dp.
- Decorative icons have `contentDescription = null`; action icons have a meaningful one.
- State is not signaled by color alone.
- Edge-to-edge and insets handled; IME does not cover the focused field.
- Reduce motion respected.
- Strings in resources; no text clipped in other languages.

## E. Scope and honesty

- Only the requested screens changed; no new libraries without asking.
- Business logic untouched; state hoisted.
- Generated Kotlin was compiled in the project, or the report says it was not.
- Report lists the checks that ran and the ones that could not.
