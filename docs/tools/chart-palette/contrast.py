#!/usr/bin/env python3
"""WCAG contrast of the chart categorical palette (design-system 2.4) and search for
replacements that keep the hue and reach 3:1 on white. Run: python3 tools/chart-palette/contrast.py"""
import colorsys

LIGHT, DARK = "#FFFFFF", "#141517"
OLD = ["#5E6AD2", "#F2B01E", "#30A46C", "#E5484D", "#0DA5C2", "#8E4EC6", "#F76B15", "#8A9099"]


def lin(c):
    c /= 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def lum(h):
    h = h.lstrip("#")
    r, g, b = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def cr(a, b):
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def darken(h, target=3.05):
    h = h.lstrip("#")
    r, g, b = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    hh, l, s = colorsys.rgb_to_hls(r, g, b)
    while cr("#%02X%02X%02X" % tuple(round(v * 255) for v in colorsys.hls_to_rgb(hh, l, s)), LIGHT) < target and l > 0:
        l -= 0.002
    return "#%02X%02X%02X" % tuple(round(v * 255) for v in colorsys.hls_to_rgb(hh, l, s))


if __name__ == "__main__":
    print("%-9s %-7s %-7s -> %-9s %-7s %-7s" % ("old", "white", "dark", "new", "white", "dark"))
    for o in OLD:
        n = o if cr(o, LIGHT) >= 3 else darken(o)
        print("%-9s %-7.2f %-7.2f -> %-9s %-7.2f %-7.2f" % (o, cr(o, LIGHT), cr(o, DARK), n, cr(n, LIGHT), cr(n, DARK)))
