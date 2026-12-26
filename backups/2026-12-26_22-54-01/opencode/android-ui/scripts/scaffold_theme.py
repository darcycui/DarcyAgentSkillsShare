#!/usr/bin/env python3
"""Scaffold a complete, non-generic Compose design system from a design direction.

Writes Color.kt, Theme.kt, Type.kt, Shape.kt, Spacing.kt, Motion.kt and (optionally) a
DESIGN.md brief so later screens, and later sessions, stay consistent.

A direction bundles the decisions that make an app feel designed instead of templated:
palette archetype, type pairing and scale, shape language, density, motion character,
layout traits and a signature move. See references/design-direction.md.

Usage:
  python3 scaffold_theme.py --list
  python3 scaffold_theme.py --direction soft-tactile
  python3 scaffold_theme.py --direction editorial-quiet --archetype oxblood-bone
  python3 scaffold_theme.py --direction poster-bold --accent "#F0501A" --fonts google
  python3 scaffold_theme.py --direction ledger-utility --package com.app \\
      --out app/src/main/java/com/app/ui/theme --brief DESIGN.md --write

Nothing is written without --write. Existing files are never overwritten without --force.
--fonts system (default) compiles with no extra files. --fonts google emits downloadable
Google Fonts code, which needs the androidx.compose.ui:ui-text-google-fonts dependency and the
font certificate array resource (confirm with the user before adding a dependency).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorlib import hex_s  # noqa: E402
from design_data import ARCHETYPES, DIRECTIONS, archetype, direction  # noqa: E402
from palette import (build_scheme, check_scheme, color_kt, families_note, print_checks,  # noqa: E402
                     theme_kt, write_guarded)

STIFFNESS = {"MediumLow": "400f", "Medium": "1500f", "MediumHigh": "3000f"}
WEIGHTS = ("Normal", "Medium", "SemiBold", "Bold")


def _r(x):
    return int(round(x))


def type_scale(t):
    """Return {slot: (size_sp, line_height_sp, weight, tracking_sp, family_role)}."""
    base, s = t["base"], t["scale"]
    disp_tr, lab_tr = t["tracking_display"], t["tracking_label"]
    big = [
        ("titleLarge", _r(base * s), 1.25, t["title_weight"], 0.0, "display"),
        ("headlineSmall", _r(base * s ** 2), 1.2, t["headline_weight"], disp_tr, "display"),
        ("headlineMedium", _r(base * s ** 3), 1.15, t["headline_weight"], disp_tr, "display"),
        ("headlineLarge", _r(base * s ** 4), 1.12, t["headline_weight"], disp_tr, "display"),
        ("displaySmall", min(_r(base * s ** 5), 56), 1.1, t["display_weight"], disp_tr, "display"),
        ("displayMedium", min(_r(base * s ** 6), 64), 1.08, t["display_weight"], disp_tr, "display"),
        ("displayLarge", min(_r(base * s ** 7), 72), 1.06, t["display_weight"], disp_tr, "display"),
    ]
    out = {}
    for slot, size, lh, w, tr, fam in big:
        out[slot] = (size, _r(size * lh), w, round(tr * size, 1), fam)
    out["titleMedium"] = (base, _r(base * 1.35), t["title_weight"], 0.0, "text")
    out["titleSmall"] = (base - 2, _r((base - 2) * 1.4), t["title_weight"], 0.0, "text")
    out["bodyLarge"] = (base, _r(base * 1.5), "Normal", 0.0, "text")
    out["bodyMedium"] = (base - 2, _r((base - 2) * 1.5), "Normal", 0.0, "text")
    out["bodySmall"] = (max(base - 4, 12), _r(max(base - 4, 12) * 1.45), "Normal", 0.0, "text")
    out["labelLarge"] = (base - 2, _r((base - 2) * 1.3), "Medium", 0.0, "text")
    out["labelMedium"] = (12, 16, "Medium", round(lab_tr * 12, 1), "text")
    out["labelSmall"] = (11, 16, "Medium", round(lab_tr * 11, 1), "text")
    return out


SLOT_ORDER = ["displayLarge", "displayMedium", "displaySmall", "headlineLarge", "headlineMedium", "headlineSmall",
              "titleLarge", "titleMedium", "titleSmall", "bodyLarge", "bodyMedium", "bodySmall",
              "labelLarge", "labelMedium", "labelSmall"]


def type_kt(pkg, d, fonts_mode):
    f = d["fonts"]
    scale = type_scale(d["type"])
    imports = [
        "androidx.compose.material3.Typography",
        "androidx.compose.ui.text.TextStyle",
        "androidx.compose.ui.text.font.FontFamily",
        "androidx.compose.ui.text.font.FontWeight",
        "androidx.compose.ui.unit.sp",
    ]
    if fonts_mode == "google":
        imports += ["androidx.compose.ui.text.googlefonts.Font", "androidx.compose.ui.text.googlefonts.GoogleFont",
                    f"{pkg}.R"]
    header = "package " + pkg + ".ui.theme\n\n" + "\n".join(f"import {i}" for i in sorted(imports)) + "\n\n"
    if fonts_mode == "google":
        fam = f"""// Downloadable Google Fonts (OFL). Needs: implementation("androidx.compose.ui:ui-text-google-fonts")
// and res/values/font_certs.xml defining R.array.com_google_android_gms_fonts_certs
// (Android Studio: right-click res > New > Font Resource File, or add a font via the Font picker).
// Until a font downloads, Compose falls back to the default family, so nothing crashes.
private val GoogleProvider = GoogleFont.Provider(
    providerAuthority = "com.google.android.gms.fonts",
    providerPackage = "com.google.android.gms",
    certificates = R.array.com_google_android_gms_fonts_certs,
)

private fun googleFamily(name: String): FontFamily {{
    val font = GoogleFont(name)
    return FontFamily(
        Font(googleFont = font, fontProvider = GoogleProvider, weight = FontWeight.Normal),
        Font(googleFont = font, fontProvider = GoogleProvider, weight = FontWeight.Medium),
        Font(googleFont = font, fontProvider = GoogleProvider, weight = FontWeight.SemiBold),
        Font(googleFont = font, fontProvider = GoogleProvider, weight = FontWeight.Bold),
    )
}}

val DisplayFamily: FontFamily = googleFamily("{f['display']}")
val TextFamily: FontFamily = googleFamily("{f['text']}")
val MonoFamily: FontFamily = googleFamily("{f['mono'] or 'JetBrains Mono'}")
"""
    else:
        fam = f"""// System families so this compiles with no extra files. Intended faces: display {f['display']},
// text {f['text']}{', mono ' + f['mono'] if f['mono'] else ''}. To use them, bundle the font files in res/font
// (check each license) or switch to downloadable fonts: re-run scaffold_theme.py with --fonts google.
val DisplayFamily: FontFamily = FontFamily.{f['display_fallback']}
val TextFamily: FontFamily = FontFamily.{f['text_fallback']}
val MonoFamily: FontFamily = FontFamily.{f['mono_fallback']}
"""
    styles = []
    for slot in SLOT_ORDER:
        size, lh, w, tr, role = scale[slot]
        family = {"display": "DisplayFamily", "text": "TextFamily"}[role]
        tr_s = f"{tr}.sp" if tr >= 0 else f"({tr}).sp"
        styles.append(f"""    {slot} = TextStyle(
        fontFamily = {family},
        fontWeight = FontWeight.{w},
        fontSize = {size}.sp,
        lineHeight = {lh}.sp,
        letterSpacing = {tr_s},
    ),""")
    body = "val AppTypography = Typography(\n" + "\n".join(styles) + "\n)\n"
    numeric = """
/** Aligned figures for prices, totals, timers. Use: Text(value, style = NumericStyle.copy(fontSize = 20.sp)) */
val NumericStyle = TextStyle(
    fontFamily = MonoFamily,
    fontFeatureSettings = "tnum",
)
"""
    return header + fam + "\n" + body + numeric


def shape_kt(pkg, d):
    xs, s, m, l, xl = d["radii"]
    return f"""package {pkg}.ui.theme

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Shapes
import androidx.compose.ui.unit.dp

// Direction: {d['name']}. Change the whole shape language here, never inside screens.
val AppShapes = Shapes(
    extraSmall = RoundedCornerShape({xs}.dp),
    small = RoundedCornerShape({s}.dp),
    medium = RoundedCornerShape({m}.dp),
    large = RoundedCornerShape({l}.dp),
    extraLarge = RoundedCornerShape({xl}.dp),
)
"""


def spacing_kt(pkg, d):
    row = {"airy": 16, "balanced": 12, "dense": 8}[d["density"]]
    return f"""package {pkg}.ui.theme

import androidx.compose.ui.unit.dp

/** 4dp grid. Density: {d['density']}. Keep rhythm: tight inside a group, loose between groups. */
object Space {{
    val xs = 4.dp
    val sm = 8.dp
    val md = 12.dp
    val lg = 16.dp
    val xl = 24.dp
    val xxl = 32.dp
    val xxxl = 48.dp
    val touch = 48.dp
    val screenMargin = {d['screen_margin']}.dp
    val rowVertical = {row}.dp
}}
"""


def motion_kt(pkg, d):
    m = d["motion"]
    stiff = STIFFNESS[m["stiffness"]]
    return f"""package {pkg}.ui.theme

import android.provider.Settings
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.FiniteAnimationSpec
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.interaction.InteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.composed
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalContext

/**
 * Motion language: one place for durations, easing and springs.
 * Rule: motion explains a change (appear, move, confirm). It never loops for decoration.
 */
object Motion {{
    const val QuickMs = {m['quick']}
    const val StandardMs = {m['standard']}
    const val EmphasizedMs = {m['emphasized']}
    const val PressScale = {m['press']}f

    val EaseOut = CubicBezierEasing(0.05f, 0.7f, 0.1f, 1f)
    val EaseIn = CubicBezierEasing(0.3f, 0f, 0.8f, 0.15f)
    val EaseInOut = CubicBezierEasing(0.2f, 0f, 0f, 1f)

    fun <T> enter(): FiniteAnimationSpec<T> = tween<T>(durationMillis = StandardMs, easing = EaseOut)
    fun <T> exit(): FiniteAnimationSpec<T> = tween<T>(durationMillis = QuickMs, easing = EaseIn)
    fun <T> emphasized(): FiniteAnimationSpec<T> = tween<T>(durationMillis = EmphasizedMs, easing = EaseOut)
    fun <T> move(): FiniteAnimationSpec<T> = spring<T>(dampingRatio = {m['damping']}f, stiffness = {stiff})
}}

/** True when the user turned animations off in system settings. Skip decorative motion then. */
@Composable
fun rememberReduceMotion(): Boolean {{
    val context = LocalContext.current
    return remember {{
        Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) == 0f
    }}
}}

/** Press feedback. Pass the same MutableInteractionSource you give to clickable(). */
fun Modifier.pressScale(
    interactionSource: InteractionSource,
    pressedScale: Float = Motion.PressScale,
): Modifier = composed {{
    val reduce = rememberReduceMotion()
    val pressed by interactionSource.collectIsPressedAsState()
    val scale by animateFloatAsState(
        targetValue = if (pressed && !reduce) pressedScale else 1f,
        animationSpec = spring(dampingRatio = 0.6f, stiffness = 600f),
        label = "pressScale",
    )
    graphicsLayer {{
        scaleX = scale
        scaleY = scale
    }}
}}
"""


def brief_md(d, p, light, dark, fonts_mode):
    f = d["fonts"]
    sc = type_scale(d["type"])
    rows = "\n".join(f"| {k} | {hex_s(light[k])} | {hex_s(dark[k])} |" for k in
                     ["background", "surfaceContainerLowest", "surfaceContainerHighest", "onSurface",
                      "onSurfaceVariant", "outlineVariant", "primary", "onPrimary", "primaryContainer",
                      "secondary", "tertiary"])
    bullets = lambda xs: "\n".join(f"- {x}" for x in xs)
    return f"""# Design brief

Direction: **{d['name']}**. {d['summary']}
Palette: **{p['id']}**. {p['note']}

Every screen follows this file. If a screen needs something this file does not cover, add the decision here first.

## Color
| Role | Light | Dark |
|---|---|---|
{rows}

Rules: neutral base carries the screen, the accent marks the one thing to do or the one thing that is active,
the tertiary appears at most once per screen as a supporting tone. Status colors come from `MaterialTheme.status`.

## Type
- Display and headings: {f['display']} (fallback {f['display_fallback']})
- Text: {f['text']} (fallback {f['text_fallback']})
{('- Figures: ' + f['mono'] + ' via NumericStyle') if f['mono'] else '- Figures: NumericStyle (tabular numerals)'}
- Scale ratio {d['type']['scale']}, base {d['type']['base']}sp; display {sc['displayLarge'][0]}sp down to label {sc['labelSmall'][0]}sp
- Font source: {fonts_mode}

## Shape and density
- Radii (extraSmall to extraLarge): {', '.join(str(r) + 'dp' for r in d['radii'])}
- Density: {d['density']}; screen margin {d['screen_margin']}dp; 4dp grid

## Motion
- Durations {d['motion']['quick']} / {d['motion']['standard']} / {d['motion']['emphasized']} ms; press scale {d['motion']['press']}
- Motion explains change only. Respect `rememberReduceMotion()`.

## Layout traits
{bullets(d['layout'])}

## Signature moves (use at least one, repeat it across screens)
{bullets(d['signature'])}

## Avoid in this direction
{bullets(d['avoid'])}

## Decisions log
| Date | Screen | Decision | Reason |
|---|---|---|---|
"""


def cmd_list():
    print(f"{'direction':<18}{'default palette':<18}{'density':<10}summary")
    print("-" * 100)
    for d in DIRECTIONS:
        print(f"{d['id']:<18}{d['archetype']:<18}{d['density']:<10}{d['summary']}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true", help="show the available directions")
    ap.add_argument("--direction")
    ap.add_argument("--archetype", help="override the direction's default palette (python3 palette.py list)")
    ap.add_argument("--accent", help="brand hex; replaces the palette accent but keeps its neutrals")
    ap.add_argument("--fonts", choices=["system", "google"], default="system")
    ap.add_argument("--package", default="com.example.app")
    ap.add_argument("--out", help="theme directory, e.g. app/src/main/java/com/app/ui/theme")
    ap.add_argument("--brief", help="path for DESIGN.md (written with --write)")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass
    if a.list:
        return cmd_list()
    if not a.direction:
        ap.error("--direction is required (see --list)")
    if a.write and not a.out:
        ap.error("--write needs --out DIR")
    try:
        d = direction(a.direction)
        p = archetype(a.archetype or d["archetype"])
    except KeyError as e:
        print(f"error: unknown id {e}. Use --list or python3 palette.py list", file=sys.stderr)
        return 2

    accent = a.accent or p["accent"]
    try:
        light, dark = build_scheme(accent, p["neutral"], None, p["tertiary"])
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    rows, ok = check_scheme(light, dark)

    files = {
        "Color.kt": color_kt(a.package, light, dark),
        "Theme.kt": theme_kt(a.package, with_type_shape=True),
        "Type.kt": type_kt(a.package, d, a.fonts),
        "Shape.kt": shape_kt(a.package, d),
        "Spacing.kt": spacing_kt(a.package, d),
        "Motion.kt": motion_kt(a.package, d),
    }
    brief = brief_md(d, p, light, dark, a.fonts)

    print(f"Direction: {d['name']}  |  palette: {p['id']}  |  accent {accent}  |  fonts: {a.fonts}")
    print(f"  {d['summary']}")
    print("  display/text/mono: " + " / ".join(str(d['fonts'][k]) for k in ("display", "text", "mono")))
    print(f"  radii {d['radii']}  density {d['density']}  motion {d['motion']['quick']}/{d['motion']['standard']}/{d['motion']['emphasized']} ms")
    print("  signature: " + d["signature"][0])
    note = families_note(accent)
    if note:
        print("\n" + note)
    print_checks(rows, ok)
    if a.fonts == "google":
        print("\nDependency note: --fonts google needs androidx.compose.ui:ui-text-google-fonts and the font "
              "certificate array resource. Ask the user before adding a dependency.")
    print("\nFiles: " + ", ".join(files) + (f", {a.brief}" if a.brief else ""))

    if not a.write:
        print("\n[review] Nothing written. Add --package P --out DIR [--brief DESIGN.md] --write to write the files.")
        return 0 if ok else 1
    if not ok:
        print("\n[skipped] Not writing files: contrast checks failed.", file=sys.stderr)
        return 1
    rc = write_guarded(a.out, files, a.force)
    if rc == 0 and a.brief:
        if os.path.exists(a.brief) and not a.force:
            print(f"[skipped] {a.brief} already exists. Merge by hand or pass --force.", file=sys.stderr)
            return 1
        os.makedirs(os.path.dirname(os.path.abspath(a.brief)), exist_ok=True)
        with open(a.brief, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(brief)
        print(f"Written: {a.brief}")
    return rc


if __name__ == "__main__":
    sys.exit(main() or 0)
