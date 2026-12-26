# DESIGN.md template

Keep this file at the project root. Read it before touching any screen. Update it when a decision
changes. `scaffold_theme.py --brief DESIGN.md` writes a first version.

```markdown
# Design brief: <App name>

## Purpose
One sentence: who uses it, for what, in what situation (one hand, outdoors, at night...).

## Direction
Name: <direction>. Palette: <archetype or brand colors>. Light-first or dark-first.

## Palette
Accent <hex> (used only for: primary action, selected state, key figure).
Neutrals: background, surface, container levels, text, secondary text.
Status: success, warning, info through MaterialTheme.status; error through colorScheme.error.

## Type
Display <face>, text <face>, mono <face or none>. Scale base <sp>, ratio <n>.
Rules: two weights per screen; numbers use tabular figures where they align.

## Shape and density
Radius small <dp>, medium <dp>, large <dp>. Row height <dp>. Screen margin <dp>.

## Layout rules
Alignment edge, how sections are grouped, when a card is allowed.

## Motion
Enter, exit, move, press feedback. Reduce-motion behavior.

## Signature
The one repeated detail.

## Never
Short list of things this app must not do (no emoji, no gradients, no second accent...).

## Open questions
Anything the user has not decided yet.
```

Keep it under one page. If it grows, the direction is not clear enough.
