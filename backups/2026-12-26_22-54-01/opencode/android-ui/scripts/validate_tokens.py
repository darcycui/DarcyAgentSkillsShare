#!/usr/bin/env python3
"""Validate (and optionally write) a color set the user has chosen.

Use this when the user brings brand colors. To get proposals instead, use palette.py or
scaffold_theme.py, which steer away from the over-used purple/blue/green defaults.

This script keeps the user's colors: the accent keeps its hue and chroma and only its
lightness moves when contrast demands it. Neutrals are derived from the background colors
you pass (or tinted lightly from the accent when you pass none). It prints every
foreground/background pair with its ratio and a suggested fix for failures.

Usage:
  python3 validate_tokens.py "#B2543A"
  python3 validate_tokens.py "#1A6B5A" --bg-light "#F7F9F8" --bg-dark "#0D1211" \\
      --text-light "#1A2622" --text-dark "#E2E8E6"
  python3 validate_tokens.py "#B2543A" --package com.myapp --out app/src/main/java/com/myapp/ui/theme --write

Without --write the result is only printed. With --write, files are written only if every
check passes, and an existing Color.kt / Theme.kt is never overwritten without --force.
Exit code: 0 all pairs pass, 1 a pair fails or a write was refused, 2 bad input.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorlib import hex_s, parse_color, ratio, rgb_to_oklch, oklch_to_rgb  # noqa: E402
from palette import build_scheme, check_scheme, color_kt, families_note, print_checks, theme_kt, write_guarded  # noqa: E402


def _rgb(h):
    return parse_color(h)[1]


def suggest_fix(name, fg, bg, need):
    """Step the foreground lightness (OKLCH) away from the background until the ratio passes."""
    L, C, H = rgb_to_oklch(fg)
    step = 0.005 if rgb_to_oklch(bg)[0] < 0.6 else -0.005
    for _ in range(200):
        L += step
        if not 0.02 < L < 0.99:
            break
        cand = oklch_to_rgb(L, C, H)
        if ratio(cand, bg) >= need:
            return f"change {name} from {hex_s(fg)} to about {hex_s(cand)}"
    return f"{name} {hex_s(fg)} cannot reach {need}:1 on {hex_s(bg)}; change the background too"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("accent", help="accent color hex (quote it in the shell)")
    ap.add_argument("--bg-light")
    ap.add_argument("--bg-dark")
    ap.add_argument("--text-light")
    ap.add_argument("--text-dark")
    ap.add_argument("--surface", help="light surface color")
    ap.add_argument("--package", default="com.example.app")
    ap.add_argument("--out")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.write and not a.out:
        ap.error("--write needs --out <dir>")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass

    try:
        _rgb(a.accent)
        given = {k: _rgb(v) for k, v in (("bg_l", a.bg_light), ("bg_d", a.bg_dark), ("tx_l", a.text_light),
                                         ("tx_d", a.text_dark), ("sf_l", a.surface)) if v}
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    neutral = neutral_d = None
    if "bg_l" in given:
        _, c, h = rgb_to_oklch(given["bg_l"])
        neutral = (h, min(c, 0.03))
    if "bg_d" in given:
        _, c, h = rgb_to_oklch(given["bg_d"])
        neutral_d = (h, min(c, 0.03))
    light, dark = build_scheme(a.accent, neutral, neutral_d)
    if "bg_l" in given:
        light["background"] = light["surface"] = given["bg_l"]
    if "sf_l" in given:
        light["surface"] = given["sf_l"]
    if "tx_l" in given:
        light["onBackground"] = light["onSurface"] = given["tx_l"]
    if "bg_d" in given:
        dark["background"] = dark["surface"] = given["bg_d"]
    if "tx_d" in given:
        dark["onBackground"] = dark["onSurface"] = given["tx_d"]

    rows, ok = check_scheme(light, dark)
    print(f"{'Scheme':<7} {'Foreground':<24} {'Background':<24} {'Ratio':>7}  {'Need':>5}  Status")
    print("-" * 86)
    for sname, fg, bg, r, need, good in rows:
        sch = light if sname == "light" else dark
        status = "ok" if good else "FAIL -> " + suggest_fix(fg, sch[fg], sch[bg], need)
        if not good:
            print(f"{sname:<7} {fg:<24} {bg:<24} {r:5.2f}:1 {need:5.1f}  {status}")
    print_checks(rows, ok)
    note = families_note(a.accent)
    if note:
        print("\n" + note)
    print("\nKey tokens (light / dark):")
    for k in ("background", "surface", "onSurface", "onSurfaceVariant", "primary", "onPrimary", "tertiary"):
        print(f"  {k:<18}{hex_s(light[k])}  {hex_s(dark[k])}")

    if a.write:
        if not ok:
            print("\n[skipped] Not writing files: contrast checks failed.", file=sys.stderr)
            return 1
        return write_guarded(a.out, {"Color.kt": color_kt(a.package, light, dark),
                                     "Theme.kt": theme_kt(a.package)}, a.force)
    print("\n[review] Nothing written. Add --package P --out DIR --write to write Color.kt and Theme.kt.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main() or 0)
