# Motion and feedback

Motion should explain a change or confirm a touch. If it does neither, remove it.

## Where motion earns its place

| Moment | Treatment |
|---|---|
| Press | Scale to 0.96 to 0.98 with a short spring, optional haptic tick (`Modifier.pressScale` in `Motion.kt`) |
| Selection change | Color and weight animate in 150 ms, indicator slides between items |
| List item added or removed | `animateItem()` placement, 200 to 250 ms |
| Value change (counts, balances) | `AnimatedContent` with a vertical slide, or a tick, not a cross-fade |
| Screen transition | Shared element for the object that persists; short fade-through otherwise |
| Expand and collapse | Size animation with `animateContentSize`, content fades in after |
| Success | One confirmation: icon draw or color flip, 300 ms, then quiet |

## Timing

| Kind | Duration |
|---|---|
| Micro (press, toggle) | 80 to 150 ms |
| Standard (enter, selection) | 200 to 250 ms |
| Emphasized (screen, hero) | 300 to 400 ms |
| Exit | 60 to 70 percent of enter |

Enter with ease-out, exit with ease-in, movement with a spring (damping 0.7 to 0.9). Do not use
linear for anything that moves on screen.

## Character by direction

Soft-tactile: springy, slightly overshooting. Ledger-utility and night-instrument: crisp and
short, values tick. Editorial and notebook: slow, gentle fades. Poster-bold: fast and decisive.
Keep one character per app.

## Reduce motion

Read the system animation scale (`rememberReduceMotion()` in `Motion.kt`). When on: replace
slides and springs with instant or fade, keep state changes visible through color and position.

## Haptics

Use a light tick for selection and a heavier one for confirm or error. Never haptics on scroll or
repeated events. Respect the system touch feedback setting.

## Feedback beyond animation

- Every action acknowledges within 100 ms (pressed state, then progress).
- Operations over about 1 second show progress; over 10 seconds show progress with a way out.
- Destructive actions: undo snackbar over a confirmation dialog when the action is reversible.
- Errors appear next to the cause and are announced to accessibility services.

## Do not

- Looping or decorative animation on content screens.
- Parallax, confetti, or bounce on routine actions.
- Animating layout properties on every frame inside long lists.
- Motion that is the only signal of a state change.
