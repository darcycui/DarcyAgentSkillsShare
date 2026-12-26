#!/usr/bin/env python3
"""Palette tool: list/pick palette archetypes, generate a full Material 3 color scheme, verify contrast.

The point of this tool is variety. Generic output keeps landing on purple, blue, or
green accents with cold gray neutrals. `pick` steers away from those families by
default and every archetype pairs its accent with a deliberately chosen neutral.

Commands:
  python3 palette.py list
  python3 palette.py pick --mood warm,editorial [--avoid common] [--count 3] [--seed 1]
  python3 palette.py make --archetype clay-sand
  python3 palette.py make --accent "#B2543A" --neutral-hue 72 --neutral-chroma 0.016
  python3 palette.py make --archetype clay-sand --format kotlin
  python3 palette.py make --archetype clay-sand --package com.app --out app/src/main/java/com/app/ui/theme --write

`make` prints the table and verifies every foreground/background pair in both schemes
(WCAG 2.2: 4.5:1 text, 3:1 components). Files are only written with --write and only
when every check passes. Existing files are never overwritten without --force.
"""
import argparse
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorlib import (COMMON_FAMILIES, best_on, family_of, hex_s, kt, oklch_to_rgb, parse_color,  # noqa: E402
                      ratio, rgb_to_oklch, tone, tone_to_L)
from design_data import ARCHETYPES, DIRECTIONS, archetype  # noqa: E402


def is_common(p):
    """True for archetypes in a family generic AI output over-uses (explicit flag or hue family)."""
    return bool(p.get("common")) or family_of(parse_color(p["accent"])[1]) in COMMON_FAMILIES

M3_ROLES = [
    "primary", "onPrimary", "primaryContainer", "onPrimaryContainer", "inversePrimary",
    "secondary", "onSecondary", "secondaryContainer", "onSecondaryContainer",
    "tertiary", "onTertiary", "tertiaryContainer", "onTertiaryContainer",
    "error", "onError", "errorContainer", "onErrorContainer",
    "background", "onBackground", "surface", "onSurface", "surfaceVariant", "onSurfaceVariant",
    "outline", "outlineVariant", "scrim", "inverseSurface", "inverseOnSurface",
    "surfaceDim", "surfaceBright", "surfaceContainerLowest", "surfaceContainerLow",
    "surfaceContainer", "surfaceContainerHigh", "surfaceContainerHighest",
]
STATUS = [("success", 150), ("warning", 80), ("info", 240)]
STATUS_ROLES = [r for n, _ in STATUS for r in (n, "on" + n.capitalize(), n + "Container", "on" + n.capitalize() + "Container")]
WHITE = (255, 255, 255)

PAIRS = [
    ("onBackground", "background", 4.5), ("onSurface", "surface", 4.5),
    ("onSurface", "surfaceContainerLowest", 4.5), ("onSurface", "surfaceContainerLow", 4.5),
    ("onSurface", "surfaceContainer", 4.5), ("onSurface", "surfaceContainerHigh", 4.5),
    ("onSurface", "surfaceContainerHighest", 4.5),
    ("onSurfaceVariant", "background", 4.5), ("onSurfaceVariant", "surfaceContainerHighest", 4.5),
    ("onSurfaceVariant", "surfaceVariant", 4.5),
    ("onPrimary", "primary", 4.5), ("primary", "background", 3.0), ("primary", "surfaceContainerHighest", 3.0),
    ("onPrimaryContainer", "primaryContainer", 4.5),
    ("onSecondary", "secondary", 4.5), ("onSecondaryContainer", "secondaryContainer", 4.5),
    ("onTertiary", "tertiary", 4.5), ("onTertiaryContainer", "tertiaryContainer", 4.5),
    ("tertiary", "background", 3.0),
    ("onError", "error", 4.5), ("error", "background", 3.0), ("onErrorContainer", "errorContainer", 4.5),
    ("outline", "background", 3.0), ("inverseOnSurface", "inverseSurface", 4.5),
] + [p for n, _ in STATUS for p in (
    (n, "background", 4.5), ("on" + n.capitalize(), n, 4.5),
    ("on" + n.capitalize() + "Container", n + "Container", 4.5))]


def _fit(L0, C, H, ref_bg, on_cands, min_vs_bg, min_on=4.5, prefer=-1):
    """Nearest lightness to L0 where the color holds min_vs_bg on ref_bg and some on-color holds min_on."""
    for i in range(0, 230):
        for sign in ((1,) if i == 0 else (prefer, -prefer)):
            L = L0 + sign * i * 0.005
            if L < 0.06 or L > 0.97:
                continue
            col = oklch_to_rgb(L, C, H)
            if ratio(col, ref_bg) < min_vs_bg:
                continue
            on, r = best_on(col, on_cands)
            if r >= min_on:
                return col, on
    raise ValueError("no feasible color for hue %.0f chroma %.3f" % (H, C))


def build_scheme(accent_hex, neutral=None, neutral_dark=None, tertiary_hue=None, secondary_hue=None):
    """Return (light, dark): dicts of role -> (r, g, b). Includes success/warning/info."""
    ar = parse_color(accent_hex)[1]
    L0, C0, H0 = rgb_to_oklch(ar)
    C0 = max(C0, 0.04)
    nh, nc = neutral if neutral else (H0, 0.008)
    nhd, ncd = neutral_dark if neutral_dark else (nh, nc * 0.9)

    def lt(h, c, t):
        return tone(h, c, t)

    # --- neutrals ---
    light = {
        "background": lt(nh, nc, 97), "surface": lt(nh, nc, 97),
        "surfaceDim": lt(nh, nc, 87), "surfaceBright": lt(nh, nc, 98.5),
        "surfaceContainerLowest": lt(nh, nc * 0.6, 99.5), "surfaceContainerLow": lt(nh, nc, 95),
        "surfaceContainer": lt(nh, nc, 93), "surfaceContainerHigh": lt(nh, nc, 91),
        "surfaceContainerHighest": lt(nh, nc, 89),
        "onBackground": lt(nh, nc * 1.2, 10), "onSurface": lt(nh, nc * 1.2, 10),
        "surfaceVariant": lt(nh, nc * 1.6, 90), "onSurfaceVariant": lt(nh, nc * 1.6, 32),
        "outline": lt(nh, nc * 1.6, 50), "outlineVariant": lt(nh, nc * 1.6, 80),
        "inverseSurface": lt(nh, nc, 20), "inverseOnSurface": lt(nh, nc, 95),
        "scrim": (0, 0, 0),
        "error": (0xB3, 0x26, 0x1E), "onError": WHITE,
        "errorContainer": (0xF9, 0xDE, 0xDC), "onErrorContainer": (0x41, 0x0E, 0x0B),
    }
    dark = {
        "background": lt(nhd, ncd, 6), "surface": lt(nhd, ncd, 6),
        "surfaceDim": lt(nhd, ncd, 6), "surfaceBright": lt(nhd, ncd, 24),
        "surfaceContainerLowest": lt(nhd, ncd, 4), "surfaceContainerLow": lt(nhd, ncd, 10),
        "surfaceContainer": lt(nhd, ncd, 12), "surfaceContainerHigh": lt(nhd, ncd, 17),
        "surfaceContainerHighest": lt(nhd, ncd, 22),
        "onBackground": lt(nhd, ncd * 1.2, 90), "onSurface": lt(nhd, ncd * 1.2, 90),
        "surfaceVariant": lt(nhd, ncd * 1.6, 30), "onSurfaceVariant": lt(nhd, ncd * 1.6, 76),
        "outline": lt(nhd, ncd * 1.6, 60), "outlineVariant": lt(nhd, ncd * 1.6, 32),
        "inverseSurface": lt(nhd, ncd, 90), "inverseOnSurface": lt(nhd, ncd, 20),
        "scrim": (0, 0, 0),
        "error": (0xF2, 0xB8, 0xB5), "onError": (0x60, 0x14, 0x10),
        "errorContainer": (0x8C, 0x1D, 0x18), "onErrorContainer": (0xF9, 0xDE, 0xDC),
    }
    ink_l = lt(nh, 0.02, 9)
    ink_d = lt(nhd, 0.02, 9)
    ref_l, ref_d = light["surfaceContainerHighest"], dark["surfaceContainerHighest"]

    # --- primary: keep the brand hue and chroma, move only lightness until it is usable ---
    light["primary"], light["onPrimary"] = _fit(L0, C0, H0, ref_l, [WHITE, ink_l], 3.0, prefer=-1)
    dark["primary"], dark["onPrimary"] = _fit(L0, C0 * 0.92, H0, ref_d, [ink_d, WHITE], 4.5, prefer=1)
    cc = min(C0 * 0.5, 0.10)
    light["primaryContainer"], light["onPrimaryContainer"] = lt(H0, cc, 90), lt(H0, min(C0 * 0.6, 0.12), 12)
    dark["primaryContainer"], dark["onPrimaryContainer"] = lt(H0, cc * 1.1, 30), lt(H0, min(C0 * 0.4, 0.06), 90)

    # --- secondary: a muted sibling of the accent ---
    sh = H0 if secondary_hue is None else secondary_hue
    sc = min(C0 * 0.30, 0.045)
    light["secondary"] = lt(sh, sc, 40)
    light["onSecondary"] = best_on(light["secondary"], [WHITE, ink_l])[0]
    light["secondaryContainer"], light["onSecondaryContainer"] = lt(sh, sc * 0.8, 90), lt(sh, sc, 15)
    dark["secondary"] = lt(sh, sc, 80)
    dark["onSecondary"] = best_on(dark["secondary"], [ink_d, WHITE])[0]
    dark["secondaryContainer"], dark["onSecondaryContainer"] = lt(sh, sc * 0.8, 30), lt(sh, sc, 90)

    # --- tertiary: a supporting tone with its own hue (default: 60 degrees around the wheel) ---
    th = (H0 + 60) % 360 if tertiary_hue is None else tertiary_hue
    tc = min(max(C0 * 0.7, 0.06), 0.12)
    light["tertiary"], light["onTertiary"] = _fit(tone_to_L(42), tc, th, ref_l, [WHITE, ink_l], 3.0, prefer=-1)
    dark["tertiary"], dark["onTertiary"] = _fit(tone_to_L(78), tc, th, ref_d, [ink_d, WHITE], 4.5, prefer=1)
    light["tertiaryContainer"], light["onTertiaryContainer"] = lt(th, min(tc * 0.5, 0.07), 90), lt(th, min(tc * 0.6, 0.08), 12)
    dark["tertiaryContainer"], dark["onTertiaryContainer"] = lt(th, min(tc * 0.55, 0.07), 30), lt(th, min(tc * 0.4, 0.05), 90)

    # --- status colors (not part of Material 3; exposed as StatusColors in the generated Theme.kt) ---
    for name, hue in STATUS:
        on = "on" + name.capitalize()
        light[name], light[on] = _fit(tone_to_L(40), 0.11, hue, ref_l, [WHITE, ink_l], 4.5, prefer=-1)
        light[name + "Container"], light[on + "Container"] = lt(hue, 0.045, 92), lt(hue, 0.07, 12)
        dark[name], dark[on] = _fit(tone_to_L(80), 0.11, hue, ref_d, [ink_d, WHITE], 4.5, prefer=1)
        dark[name + "Container"], dark[on + "Container"] = lt(hue, 0.05, 25), lt(hue, 0.04, 90)

    light["inversePrimary"], dark["inversePrimary"] = dark["primary"], light["primary"]
    return light, dark


def check_scheme(light, dark):
    """Return (rows, all_ok). Row: (scheme, fg, bg, ratio, need, ok)."""
    rows, ok_all = [], True
    for sname, sch in (("light", light), ("dark", dark)):
        for fg, bg, need in PAIRS:
            r = ratio(sch[fg], sch[bg])
            ok = r >= need
            ok_all &= ok
            rows.append((sname, fg, bg, r, need, ok))
    return rows, ok_all


# ---------------------------------------------------------------- Kotlin output
def cap(s):
    return s[0].upper() + s[1:]


def color_kt(pkg, light, dark):
    out = [f"package {pkg}.ui.theme", "", "import androidx.compose.ui.graphics.Color", "",
           "// Generated by palette.py. Hex values live only in this file; screens use MaterialTheme.colorScheme.*", ""]
    for prefix, sch in (("Light", light), ("Dark", dark)):
        for k in M3_ROLES + STATUS_ROLES:
            out.append(f"internal val {prefix}{cap(k)} = Color({kt(sch[k])})")
        out.append("")
    return "\n".join(out)


def _scheme_block(prefix, fn):
    lines = [f"private val {prefix}Colors = {fn}("]
    for r in M3_ROLES:
        lines.append(f"    {r} = {prefix}{cap(r)},")
    lines.append(")")
    return "\n".join(lines)


def _status_block(prefix):
    args = ",\n".join(f"    {r} = {prefix}{cap(r)}" for r in STATUS_ROLES)
    return f"internal val {prefix}Status = StatusColors(\n{args},\n)"


def theme_kt(pkg, with_type_shape=False):
    status_fields = ",\n".join(f"    val {r}: Color" for r in STATUS_ROLES)
    extra_args = ",\n        typography = AppTypography,\n        shapes = AppShapes" if with_type_shape else ""
    return f"""package {pkg}.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color

// Requires Material 3 1.2.0 or newer (surfaceContainer* roles).
{_scheme_block("Light", "lightColorScheme")}

{_scheme_block("Dark", "darkColorScheme")}

/** Success, warning and info are not part of Material 3. Read them with MaterialTheme.status. */
@Immutable
data class StatusColors(
{status_fields},
)

{_status_block("Light")}

{_status_block("Dark")}

val LocalStatusColors = staticCompositionLocalOf {{ LightStatus }}

val MaterialTheme.status: StatusColors
    @Composable
    @ReadOnlyComposable
    get() = LocalStatusColors.current

@Composable
fun AppTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit,
) {{
    CompositionLocalProvider(LocalStatusColors provides if (darkTheme) DarkStatus else LightStatus) {{
        MaterialTheme(
            colorScheme = if (darkTheme) DarkColors else LightColors{extra_args},
            content = content,
        )
    }}
}}
"""


def write_guarded(out_dir, files, force):
    """Write {name: text} into out_dir. Refuse to overwrite unless force. Returns exit code."""
    existing = [n for n in files if os.path.exists(os.path.join(out_dir, n))]
    if existing and not force:
        print(f"\n[skipped] {', '.join(existing)} already exist in {out_dir}. Merge by hand "
              "(do not create a second design system) or pass --force.", file=sys.stderr)
        return 1
    os.makedirs(out_dir, exist_ok=True)
    for name, text in files.items():
        with open(os.path.join(out_dir, name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    print(f"\nWritten to {out_dir}: " + ", ".join(files))
    return 0


# ---------------------------------------------------------------- reporting
def print_scheme(light, dark, accent_hex):
    keys = ["background", "surfaceContainerLowest", "surfaceContainer", "surfaceContainerHighest", "onSurface",
            "onSurfaceVariant", "outlineVariant", "primary", "onPrimary", "primaryContainer", "secondary",
            "tertiary", "error", "success", "warning", "info"]
    print(f"{'role':<26}{'light':<10}{'dark':<10}")
    print("-" * 46)
    for k in keys:
        print(f"{k:<26}{hex_s(light[k]):<10}{hex_s(dark[k]):<10}")


def print_checks(rows, ok):
    bad = [r for r in rows if not r[5]]
    print(f"\nContrast: {len(rows) - len(bad)}/{len(rows)} pairs pass (4.5:1 text, 3:1 components)")
    for sname, fg, bg, r, need, _ in bad:
        print(f"  FAIL {sname:<5} {fg} on {bg}: {r:.2f}:1 (need {need})")


def families_note(accent_hex):
    fam = family_of(parse_color(accent_hex)[1])
    if fam in COMMON_FAMILIES:
        return (f"Note: this accent is in the '{fam}' family, one that generic AI output over-uses. "
                "Keep it only if the brand requires it, and pair it with a warm or otherwise distinctive "
                "neutral and a supporting tone from another family.")
    return None


# ---------------------------------------------------------------- commands
def cmd_list(a):
    print(f"{'id':<20}{'family':<9}{'dark-first':<11}{'accent':<9}moods")
    print("-" * 78)
    for p in ARCHETYPES:
        fam = family_of(parse_color(p["accent"])[1])
        flag = "yes" if p["dark_first"] else ""
        mark = "*" if is_common(p) else ""
        print(f"{p['id']:<20}{fam + mark:<9}{flag:<11}{p['accent']:<9}{', '.join(p['moods'])}")
    print("\n* = a family generic AI output over-uses. `pick` skips these unless you pass --avoid none.")


def cmd_pick(a):
    avoid, avoid_tokens = set(), set()
    if a.avoid and a.avoid.lower() != "none":
        for tok in a.avoid.split(","):
            tok = tok.strip().lower()
            avoid_tokens.add(tok)
            avoid |= COMMON_FAMILIES if tok == "common" else {tok}
    wanted = {m.strip().lower() for m in (a.mood or "").split(",") if m.strip()}
    rng = random.Random(a.seed)
    cands = []
    for p in ARCHETYPES:
        fam = family_of(parse_color(p["accent"])[1])
        if fam in avoid or ("common" in avoid_tokens and is_common(p)):
            continue
        score = 2 * len(wanted & set(p["moods"]))
        if a.dark_first and p["dark_first"]:
            score += 1
        if a.light_first and not p["dark_first"]:
            score += 1
        cands.append((score, rng.random(), p, fam))
    cands.sort(key=lambda x: (-x[0], x[1]))
    if not cands:
        print("No archetype matches. Loosen --avoid.", file=sys.stderr)
        return 1
    for score, _, p, fam in cands[:a.count]:
        light, dark = build_scheme(p["accent"], p["neutral"], None, p["tertiary"])
        dirs = [d["id"] for d in DIRECTIONS if d["archetype"] == p["id"] or p["id"] in d["alternates"]]
        print(f"{p['id']}  ({fam}{', dark-first' if p['dark_first'] else ''})")
        print(f"  accent {p['accent']}  light bg {hex_s(light['background'])}  dark bg {hex_s(dark['background'])}  "
              f"text {hex_s(light['onSurface'])}  support {hex_s(light['tertiary'])}")
        print(f"  {p['note']}")
        if dirs:
            print(f"  fits directions: {', '.join(dirs)}")
        print(f"  generate: python3 palette.py make --archetype {p['id']}\n")
    return 0


def cmd_make(a):
    if not a.archetype and not a.accent:
        print("error: pass --archetype ID or --accent HEX", file=sys.stderr)
        return 2
    neutral, tert = None, None
    accent = a.accent
    if a.archetype:
        try:
            p = archetype(a.archetype)
        except KeyError:
            print(f"error: unknown archetype '{a.archetype}'. Run: python3 palette.py list", file=sys.stderr)
            return 2
        accent = accent or p["accent"]
        neutral, tert = p["neutral"], p["tertiary"]
    if a.neutral_hue is not None or a.neutral_chroma is not None:
        neutral = (a.neutral_hue if a.neutral_hue is not None else (neutral[0] if neutral else 80),
                   a.neutral_chroma if a.neutral_chroma is not None else (neutral[1] if neutral else 0.01))
    if a.tertiary_hue is not None:
        tert = a.tertiary_hue
    try:
        parse_color(accent)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    light, dark = build_scheme(accent, neutral, None, tert)
    rows, ok = check_scheme(light, dark)

    if a.format == "json":
        print(json.dumps({"accent": accent, "light": {k: hex_s(v) for k, v in light.items()},
                          "dark": {k: hex_s(v) for k, v in dark.items()}, "contrast_ok": ok}, indent=2))
    elif a.format == "kotlin":
        print("// ===== Color.kt =====\n" + color_kt(a.package, light, dark))
        print("// ===== Theme.kt =====\n" + theme_kt(a.package))
    else:
        print(f"accent {accent}  ({family_of(parse_color(accent)[1])})\n")
        print_scheme(light, dark, accent)
        note = families_note(accent)
        if note:
            print("\n" + note)
    print_checks(rows, ok) if a.format != "json" else None

    if a.write:
        if not a.out:
            print("error: --write needs --out DIR", file=sys.stderr)
            return 2
        if not ok:
            print("\n[skipped] Not writing files: contrast checks failed.", file=sys.stderr)
            return 1
        return write_guarded(a.out, {"Color.kt": color_kt(a.package, light, dark),
                                     "Theme.kt": theme_kt(a.package)}, a.force)
    if a.format == "table":
        print("\n[review] Nothing written. Add --package P --out DIR --write to write Color.kt and Theme.kt.")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="show every archetype")
    p = sub.add_parser("pick", help="suggest archetypes by mood, skipping over-used hue families")
    p.add_argument("--mood", help="comma list, e.g. warm,editorial,night,playful,technical,calm,bold,soft")
    p.add_argument("--avoid", default="common", help="hue families to skip: common (default), none, or e.g. blue,green")
    p.add_argument("--count", type=int, default=3)
    p.add_argument("--seed", type=int, default=0, help="changes tie-breaking so repeated runs can differ")
    p.add_argument("--dark-first", action="store_true")
    p.add_argument("--light-first", action="store_true")
    m = sub.add_parser("make", help="generate and verify a full scheme")
    m.add_argument("--archetype")
    m.add_argument("--accent", help="hex; overrides the archetype accent")
    m.add_argument("--neutral-hue", type=float)
    m.add_argument("--neutral-chroma", type=float)
    m.add_argument("--tertiary-hue", type=float)
    m.add_argument("--format", choices=["table", "json", "kotlin"], default="table")
    m.add_argument("--package", default="com.example.app")
    m.add_argument("--out")
    m.add_argument("--write", action="store_true")
    m.add_argument("--force", action="store_true")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass
    sys.exit({"list": cmd_list, "pick": cmd_pick, "make": cmd_make}[a.cmd](a) or 0)


if __name__ == "__main__":
    main()
