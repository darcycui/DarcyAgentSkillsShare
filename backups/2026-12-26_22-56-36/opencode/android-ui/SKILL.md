---
name: android-ui
description: >
  Build, rework, or audit the UI layer of native Android apps (Kotlin, Jetpack Compose, or XML Views).
  UI mode: designed, minimalist screens with a chosen direction, non-generic palette, type, motion.
  Security mode: WebView, exported components, deep links, intents, crypto, build and supply chain.
  Security mode is read-only unless asked to fix.
license: MIT
compatibility: opencode, Claude Code, Cursor, Windsurf, Codex, Gemini, Copilot
metadata:
  platform: android
  language: kotlin
  version: "3.0.0"
---

# Android UI (Build and Audit)

One skill, two jobs in the UI layer of native Android apps (Kotlin, Jetpack Compose, XML Views):

- **UI mode**: build, reconstruct, or tidy UI that is minimal but clearly designed, not templated.
- **Security mode**: audit the frontend layer for exploitable gaps, with scanner support and manual tracing.

> **Scope.** Not a replacement for a penetration test, a backend review, or a human design critique.
> Verify generated code against the official Android docs for the project's AndroidX versions. If a
> rule here conflicts with an explicit user request, follow the user and state the consequence in one sentence.

## Choosing the mode

| Mode | Triggers |
|---|---|
| UI | "Redesign this screen", "Make it look like the screenshot", "Theme my app", "Fix spacing", "It looks flat" |
| Security | "Audit the login screen", "Is my WebView safe", "Pre-release scan", "Find hardcoded secrets" |
| Mixed | "Tidy this screen and make sure it is secure": UI first, then Security over the same scope |

If unclear, ask one question: "Is this about how it looks and works, how safe it is, or both?"

## What to read (only what the task needs)

| Task | Read |
|---|---|
| New screen or rebuild from a screenshot | `clarifying-questions.md`, `reconstruction-workflow.md`, `design-direction.md`, `compose-patterns.md` |
| Choosing a look, theme, brand | `design-direction.md`, `color-and-contrast.md`, `typography-spacing.md`, `design-brief-template.md` |
| Layout, hierarchy, "feels stiff or flat" | `layout-and-composition.md`, `motion-and-feedback.md` |
| Final UI review | `anti-slop-checklist.md` |
| Starting a security audit | `security-workflow.md`, `threat-models.md`, `checklist.md` |
| WebView or `AndroidView` | `webview.md`, `compose-risks.md` |
| Manifest, deep links, intents, providers | `components-intents.md` |
| Login, PIN, payment, personal data | `sensitive-data-ui.md`, `crypto-auth.md`, `compose-risks.md` |
| Inputs, navigation arguments, taint findings | `input-and-state.md`, `taint-guide.md` |
| Network, storage, secrets | `network-storage.md` |
| Release build, dependencies, CI | `build-supply-chain.md` |
| Writing the report | `checklist.md`, `report-template.md` |

All paths are under `references/`. Scripts: use `python3`; quote hex colors in the shell (`"#B2543A"`).

---

## UI mode: workflow

1. **Clarify.** Read `clarifying-questions.md`. If a trigger condition holds, ask (at most 4 questions, multiple choice, with your recommended default).
2. **Audit what exists.** Find `Theme.kt`, `Color.kt`, `Type.kt`, `themes.xml`, `DESIGN.md`. Use them. Do not create a second design system.
3. **Settle the direction** (`design-direction.md`).
   - Brand colors or a screenshot given: keep the palette, choose type, shape, density, motion.
   - Nothing given: `python3 scripts/palette.py pick --mood <words>` and `python3 scripts/scaffold_theme.py --list`; offer two or three directions in two sentences each. Do not decide silently.
4. **Write tokens before screens.**
   - From a direction: `python3 scripts/scaffold_theme.py --direction <name> --package <pkg> --out <theme dir> --brief DESIGN.md --write` (after the user agrees to the printed values).
   - From user colors: `python3 scripts/validate_tokens.py "<accent>" [--bg-light ..] [--bg-dark ..] --write`.
   - Ask before adding the Google Fonts dependency (`--fonts google`). The default is system fallbacks.
5. **Build screens** with `compose-patterns.md` (or the XML equivalents). Compose hierarchy first (`layout-and-composition.md`): focal point, one primary action, grouping by space, tonal surfaces before cards.
6. **Add feedback** (`motion-and-feedback.md`): press state, selection change, value changes, reduce-motion.
7. **Run checks:** `python3 scripts/lint_ui.py <project>`, `python3 scripts/contrast.py <fg> <bg>`.
8. **Self-review** with `anti-slop-checklist.md`, then verify compilation (Safety rules) and report.

## UI mode: hard rules (these do not bend without the user asking)

**Emoji and decoration**
- No emoji in UI, strings, file names, comments, or commits. No glyph stand-ins for icons; use vector icons.
- An icon appears only if it carries meaning or an action.

**Ask, do not guess**
- Unclear platform, purpose, real data, or direction: ask. A screenshot is the structural reference; ask whether colors and fonts stay.
- No invented features, marketing copy, or realistic-looking dummy data. Placeholders are marked as such.

**Color**
- All colors go through theme tokens. No `Color(0xFF...)` in screens.
- One accent, used for meaning. Status colors are separate tokens.
- Contrast 4.5:1 for text, 3:1 for large text and components, in light and dark. Never lower a threshold to pass.
- Do not default to purple, indigo, blue, or green. Use `palette.py pick`, or the user's own brand colors (a blue brand stays blue).
- No decorative gradients or glows unless asked.

**Layout and type**
- 4dp grid; 48dp touch targets; usable at font scale 1.3 and width 360dp; edge-to-edge with insets.
- Type from the theme scale, `sp` for text, `dp` for distance. Two weights per screen.

**Accessibility**
- Meaningful `contentDescription` on action icons, `null` on decorative ones. State never by color alone.

**Scope**
- Change only what was asked. No architecture refactors, library swaps, or new dependencies unasked. Do not touch business logic.

## UI mode: craft defaults (use judgment, state when you deviate)

These make the difference between "correct" and "designed". Break them on purpose, not by accident.

- A direction, written in `DESIGN.md`, applied to every screen.
- One focal point per screen with clear scale contrast (display about 3x body).
- Tinted neutrals with 3 to 4 surface levels and 3 text levels, instead of one gray.
- Rows with hairlines or one tonal container per group instead of a card per row.
- One shape language (three radii), one signature detail repeated.
- Feedback on every touch; numbers tick or slide instead of cross-fading.
- Group spacing larger than inner spacing; rhythm, not uniform gaps.

---

## Safety rules (MANDATORY, all modes)

- **Verify before pushing.** If the project has Gradle, run the relevant compile and unit tests (for example `./gradlew compileDebugKotlin` then `:app:testDebugUnitTest`) and fix until they pass BEFORE pushing. If they cannot run here (no JDK or SDK), say so and limit changes to small pieces that are certainly safe. Generated theme files are not compiled by the scripts.
- **One commit, one complete compilable thing.** No dangling parameter, missing import, or half function. Split big changes into sequential commits that each build.
- **Fix forward, do not back up.** A broken build is fixed in the change, not by undoing the design. Rollback is the user's decision.
- **Keep project conventions.** Strings through resources, existing names and structure. Do not change working conventions unasked.
- **Report what was verified.** Name the checks that ran (compile, tests, linter, contrast, scanner) and those that could not.

---

## Security mode: workflow

1. **Scope and context.** Folder, module, variant, targetSdk, what data the app handles, which attacker matters. Ask if unclear. Stay inside the given folder. Only the user's own or an authorized app.
2. **Scan:** `python3 scripts/scan.py <project> --format md --out security-report.md`.
   Useful flags: `--min-confidence medium`, `--fail-on high`, `--format sarif`, `--baseline FILE`, `--write-baseline FILE`, `--include-tests`, `--no-taint`. `--list-rules` shows every rule with its CWE and MASVS area.
3. **Triage every finding** as confirmed, possible, or false positive after reading the code. Findings with `flow:` come from source-to-sink analysis (`taint-guide.md`).
4. **Trace what the scanner cannot:** exported components and deep link logic, authorization, token lifecycle, share and open-file paths, push payloads, release configuration (`threat-models.md`, manual list in `checklist.md`).
5. **Report** with `report-template.md`: severity order, location, attacker precondition, impact, concrete fix, how to verify, and what was not checked.
6. **Fix only when asked.** One finding, one change, compile after each, then re-scan and say what disappeared.

## Security mode: hard rules

- Read-only by default: no file edits, dependency additions, or build changes unless asked.
- No exploits, malware, or ready-to-use PoCs. Describe reproduction in one conceptual line for the user's own app.
- Never print a full secret: at most the first 4 characters, and recommend rotation.
- Never say "safe" or "secure". Say "no issues found in this pass" and list what was out of scope.
- Separate debug from release; downgrade debug-only findings but record ones that can leak into release.
- Ask when context changes severity (public or internal, sensitive data, release target).
- A scanner exit code of 2 or "Nothing was scanned" is not a clean result.
- No emoji in reports or code.

## Security mode: severity

| Level | Meaning | Examples |
|---|---|---|
| critical | Directly exploitable, high impact | Trust-all TLS, private key or live payment key in the repo, hardcoded encryption key |
| high | Exploitable under mild conditions | Untrusted URL in `loadUrl`, intent redirection, exported provider without permission, debuggable release |
| medium | Needs conditions or weakens a defense | No `FLAG_SECURE` on a sensitive screen, `allowBackup`, dynamic dependency versions |
| low | Hardening | Stack traces to UI, minify off, minSdk low |
| info | Point to check manually | Deep link parameter, no dependency verification |

## Coverage

WebView and web content; components, intents, deep links, providers; sensitive data on screen and device;
input validation and source-to-sink flows; network, storage, crypto, and auth on the client; Compose
specifics; build, release, dependencies, and sensitive files in the repo.

## Suppressing false positives

```kotlin
// sec-ignore: W-JS local content from assets, no external URLs loaded
settings.javaScriptEnabled = true
```

Same line or the line above; a reason is required or the suppression is ignored. In the manifest:
`<!-- sec-ignore: M-EXPORT reason -->` directly above the element. File-level findings
(`F-*`, `G-NO-VERIFY`) are handled with a baseline instead.

---

## Handling script output

- `lint_ui.py` violations: fix each before continuing. If intentional, `// ui-ignore: RULE_ID reason` on the line or above, and mention it in the report.
- `contrast.py` fails: adjust the tokens and re-run. Do not lower the threshold.
- `validate_tokens.py` or `scaffold_theme.py` reports a failing pair: apply the suggested lightness or pick another value, re-run until all pass. Files are written only with `--write` and only when all checks pass; existing files are not overwritten without `--force`.
- `palette.py pick` returns only common-family candidates: widen the mood list, do not fall back to a blue or purple default.
- `scan.py` exits 2: wrong path or no sources. Fix and rerun.
- Any other non-zero exit: report the error verbatim and ask for context. Do not guess.

## File map

| File | Contents |
|---|---|
| `references/design-direction.md` | Directions, how to choose and apply one |
| `references/color-and-contrast.md` | Non-generic palettes, contrast rules, brand colors |
| `references/typography-spacing.md` | Type pairings and scale, spacing, shape, elevation |
| `references/layout-and-composition.md` | Hierarchy, grouping, density, states, adaptive layouts |
| `references/motion-and-feedback.md` | Where motion belongs, timing, reduce motion |
| `references/design-brief-template.md` | `DESIGN.md` template |
| `references/anti-slop-checklist.md` | Final UI checklist |
| `references/clarifying-questions.md` | When and how to ask |
| `references/compose-patterns.md`, `reconstruction-workflow.md` | Code patterns, rebuilding from a screenshot |
| `references/security-workflow.md` | End-to-end audit procedure |
| `references/threat-models.md` | Attackers and checks by app type |
| `references/taint-guide.md` | Reading source-to-sink findings |
| `references/crypto-auth.md` | Keys, biometric, tokens, TLS |
| `references/build-supply-chain.md` | Release, dependencies, repo hygiene, CI |
| `references/checklist.md` | Numbered rule list and manual checks |
| `references/webview.md`, `components-intents.md`, `sensitive-data-ui.md`, `input-and-state.md`, `network-storage.md`, `compose-risks.md` | Topic guides |
| `references/report-template.md` | Report format |
| `scripts/palette.py` | Palette archetypes, `pick`, `make` |
| `scripts/scaffold_theme.py` | Writes Color, Theme, Type, Shape, Spacing, Motion, `DESIGN.md` |
| `scripts/validate_tokens.py` | Validates user-chosen colors, optional write |
| `scripts/contrast.py` | WCAG contrast calculator |
| `scripts/lint_ui.py` | UI style linter (includes template-palette and uniform-radius checks) |
| `scripts/scan.py` | Security scanner (rules in `sec_rules.py`, flow in `sec_taint.py`, structure in `sec_android.py`) |

`colorlib.py`, `design_data.py`, `sec_common.py` are support modules; do not run them directly.

## Finding the scripts

`scripts/...` is relative to this skill folder. Use the base directory given when the skill loads, or:

```
find ~/.config/opencode .opencode ~/.claude .claude -path '*android-ui/scripts/scan.py' 2>/dev/null
```

## Verification checklist

- [ ] Direction chosen (or user brand kept) and recorded in `DESIGN.md`.
- [ ] Tokens in one place; no `Color(0xFF...)` or ad-hoc `fontSize` in screens.
- [ ] Palette is not a purple, indigo, blue, or green default unless the user chose it.
- [ ] Touch targets 48dp; usable at font scale 1.3.
- [ ] `lint_ui.py` clean or overridden with reasons; `contrast.py` passes for every pair.
- [ ] `scan.py` run and every finding classified; limits stated in the report.
- [ ] Compilation verified, or the report says it could not be.
- [ ] Anti-slop checklist reviewed.
