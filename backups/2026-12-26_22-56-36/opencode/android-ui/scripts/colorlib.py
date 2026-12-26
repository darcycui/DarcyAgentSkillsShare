#!/usr/bin/env python3
"""Color math shared by palette.py, scaffold_theme.py and validate_tokens.py.

Pure standard library. Works in OKLCH (perceptually uniform lightness, so a
tone ramp keeps its hue) and converts to sRGB with chroma reduction when a
color falls outside the sRGB gamut.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from contrast import parse as parse_color, ratio  # noqa: E402,F401


def _to_lin(c8):
    c = c8 / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _from_lin(x):
    x = max(0.0, min(1.0, x))
    return 12.92 * x if x <= 0.0031308 else 1.055 * (x ** (1 / 2.4)) - 0.055


def rgb_to_oklab(rgb):
    r, g, b = (_to_lin(c) for c in rgb)
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_, m_, s_ = (math.copysign(abs(v) ** (1 / 3), v) for v in (l, m, s))
    return (0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
            1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
            0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_)


def _oklab_to_lin(L, a, b):
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)


def rgb_to_oklch(rgb):
    L, a, b = rgb_to_oklab(rgb)
    return L, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360.0


def _in_gamut(lin, eps=1e-4):
    return all(-eps <= v <= 1 + eps for v in lin)


def oklch_to_rgb(L, C, h):
    """OKLCH to an sRGB (r, g, b) int tuple. Reduces chroma until the color fits the gamut."""
    L = max(0.0, min(1.0, L))
    hr = math.radians(h)

    def lin(c):
        return _oklab_to_lin(L, c * math.cos(hr), c * math.sin(hr))

    if C <= 0 or _in_gamut(lin(C)):
        use = max(C, 0.0)
    else:
        lo, hi = 0.0, C
        for _ in range(28):
            mid = (lo + hi) / 2
            if _in_gamut(lin(mid)):
                lo = mid
            else:
                hi = mid
        use = lo
    return tuple(round(_from_lin(v) * 255) for v in lin(use))


def tone_to_L(t):
    """Material-style tone (CIE L*, 0-100) to OKLab lightness."""
    y = ((t + 16) / 116) ** 3 if t > 8 else t / 903.3
    return y ** (1 / 3)


def tone(h, c, t):
    return oklch_to_rgb(tone_to_L(t), c, h)


# Hue families in OKLCH degrees (approximate boundaries).
_FAMILIES = [
    (15, "rose"), (37, "red"), (68, "orange"), (92, "amber"), (118, "yellow"),
    (140, "lime"), (172, "green"), (198, "teal"), (235, "cyan"), (268, "blue"),
    (288, "indigo"), (325, "purple"), (352, "magenta"), (361, "rose"),
]

# The families that generic AI output keeps picking. Used to steer away from them.
COMMON_FAMILIES = {"blue", "indigo", "purple", "green", "teal", "cyan"}


def hue_family(h, c=0.1):
    if c < 0.03:
        return "neutral"
    for limit, name in _FAMILIES:
        if h < limit:
            return name
    return "rose"


def family_of(rgb):
    _, c, h = rgb_to_oklch(rgb)
    return hue_family(h, c)


def hex_s(rgb):
    return "#%02X%02X%02X" % tuple(rgb)


def kt(rgb):
    return "0xFF%02X%02X%02X" % tuple(rgb)


def best_on(color, candidates):
    """Pick the candidate with the highest contrast against color. Returns (rgb, ratio)."""
    scored = [(ratio(c, color), c) for c in candidates]
    r, c = max(scored, key=lambda x: x[0])
    return c, r
