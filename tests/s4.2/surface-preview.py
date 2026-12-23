#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-2.0-or-later
#
# [AERODOCK-S4.2]
#
# AeroDock — S4.2 surface preview generator (authoring / design aid).
#
# Re-renders the EXACT layer stack of contents/ui/GlassSurface.qml by
# PARSING the component's tuning properties from the shipped QML file
# (single source of truth: the previews can never drift from the
# implementation — the same discipline as tests/s4.1/ladder-equality.mjs
# reading ladderFit out of main.qml).
#
# What this is NOT: it is not a Plasma render and not a runtime check.
# It approximates the scene-graph compositing (flat RGBA layers, same
# geometry math) to give a wallpaper-independent visual reference for
# the stage's quantitative evaluation and for the user's V6 tuning
# discussion; runtime appearance is verified on the target machine by
# the tests/s4.2/README.md kit.
#
# Requires: Pillow (optional, authoring-only; the product package has
# no Python dependency).
#
# Usage:  python3 tests/s4.2/surface-preview.py [--out tests/s4.2/previews]

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent.parent
QML = ROOT / "panel" / "org.aerodock.panel" / "contents" / "ui" / "GlassSurface.qml"

# ---------------------------------------------------------------- parsing
PROP_RE = re.compile(
    r"^\s*property\s+(color|int|real)\s+(\w+)\s*:\s*"
    r"(\"[^\"]*\"|[-\w.]+)",
    re.M)


def parse_properties(path: Path) -> dict:
    src = path.read_text(encoding="utf-8")
    props: dict = {}
    for typ, name, value in PROP_RE.findall(src):
        value = value.strip('"')
        if typ == "color":
            v = value.lstrip("#")
            props[name] = tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))
        elif typ == "int":
            props[name] = int(float(value))
        else:
            props[name] = float(value)
    return props


REQUIRED = [
    "surfaceColor", "surfaceOpacity", "cornerRadius",
    "outlineWidth", "outlineOpacity",
    "glowInset", "glowOpacity",
    "highlightInset", "highlightY", "highlightHeight", "highlightOpacity",
    "shadowGrowNear", "shadowAlphaNear",
    "shadowGrowMid", "shadowAlphaMid",
    "shadowGrowFar", "shadowAlphaFar",
]

# The geometry constants mirrored from main.qml (S2/S4.1, for realism only)
ICON_EDGE, SPACING, MARGIN = 48, 4, 8


# ---------------------------------------------------------------- rendering
def make_wallpaper(kind: str, w: int, h: int) -> Image.Image:
    img = Image.new("RGB", (w, h))
    dr = ImageDraw.Draw(img)
    if kind == "dark":
        base, blobs = [(10, 12, 20), (22, 26, 38)], [
            ((w // 4, h // 4), 90, (30, 40, 70)),
            ((3 * w // 4, 3 * h // 4), 70, (48, 30, 55))]
    elif kind == "mid":
        base, blobs = [(30, 60, 90), (70, 40, 80)], [
            ((w // 3, h // 2), 95, (240, 130, 60)),
            ((2 * w // 3, h // 4), 80, (40, 170, 160))]
    else:
        base, blobs = [(180, 190, 205), (235, 240, 245)], [
            ((w // 3, h // 3), 90, (160, 175, 200)),
            ((2 * w // 3, 2 * h // 3), 80, (255, 250, 240))]
    for y in range(h):
        t = y / max(1, h - 1)
        dr.line([(0, y), (w, y)],
                fill=tuple(int(base[0][i] + (base[1][i] - base[0][i]) * t)
                           for i in range(3)))
    layer = Image.new("RGB", (w, h), (0, 0, 0))
    ld = ImageDraw.Draw(layer)
    for (cx, cy), r, col in blobs:
        ld.ellipse([cx - r, cy - r * 0.7, cx + r, cy + r * 0.7], fill=col)
    return Image.blend(img, layer.filter(ImageFilter.GaussianBlur(30)), 0.55)


def draw_icons(img: Image.Image, x0: int, y0: int, dw: int, dh: int, n: int,
               vertical: bool = False) -> None:
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(layer)
    palette = [(61, 124, 202), (232, 96, 86), (94, 173, 84),
               (240, 173, 50), (155, 99, 213), (70, 130, 180),
               (200, 120, 90), (90, 160, 120), (180, 100, 160), (120, 180, 90)]
    if vertical:
        ix = x0 + (dw - ICON_EDGE) // 2
        iy = y0 + MARGIN
        for k in range(n):
            by = iy + k * (ICON_EDGE + SPACING)
            _icon(dr, ix, by, palette[k % len(palette)])
    else:
        ix = x0 + MARGIN
        iy = y0 + (dh - ICON_EDGE) // 2
        for k in range(n):
            bx = ix + k * (ICON_EDGE + SPACING)
            _icon(dr, bx, iy, palette[k % len(palette)])
    img.alpha_composite(layer)


def _icon(dr, x: int, y: int, col) -> None:
    dr.rounded_rectangle([x, y, x + ICON_EDGE, y + ICON_EDGE], radius=12,
                         fill=col + (235,))
    cx, cy = x + ICON_EDGE // 2, y + ICON_EDGE // 2
    dr.ellipse([cx - 14, cy - 14, cx + 14, cy + 14],
               outline=(255, 255, 255, 230), width=4)


def draw_surface(wall: Image.Image, x0: int, y0: int, dw: int, dh: int,
                 p: dict, icons: bool = False, n: int = 0,
                 vertical: bool = False) -> None:
    r = min(p["cornerRadius"], min(dw, dh) // 2)

    def layer() -> tuple:
        im = Image.new("RGBA", wall.size, (0, 0, 0, 0))
        return im, ImageDraw.Draw(im)

    # 1. shadow rings (border-only, grown)
    for grow, a in ((p["shadowGrowFar"], p["shadowAlphaFar"]),
                    (p["shadowGrowMid"], p["shadowAlphaMid"]),
                    (p["shadowGrowNear"], p["shadowAlphaNear"])):
        if a <= 0 or grow <= 0:
            continue
        im, dr = layer()
        dr.rounded_rectangle(
            [x0 - grow, y0 - grow, x0 + dw + grow, y0 + dh + grow],
            radius=r + grow, outline=(0, 0, 0, int(round(a * 255))),
            width=grow)
        wall.alpha_composite(im)
    # 2. base fill
    im, dr = layer()
    dr.rounded_rectangle([x0, y0, x0 + dw, y0 + dh], radius=r,
                         fill=p["surfaceColor"] +
                         (int(round(p["surfaceOpacity"] * 255)),))
    wall.alpha_composite(im)
    # 3. outline
    im, dr = layer()
    dr.rounded_rectangle([x0, y0, x0 + dw, y0 + dh], radius=r,
                         outline=(255, 255, 255,
                                  int(round(p["outlineOpacity"] * 255))),
                         width=p["outlineWidth"])
    wall.alpha_composite(im)
    # 4. inner glow line
    gi, a = p["glowInset"], p["glowOpacity"]
    if a > 0:
        im, dr = layer()
        dr.rounded_rectangle([x0 + gi, y0 + gi, x0 + dw - gi, y0 + dh - gi],
                             radius=max(0, r - gi),
                             outline=(255, 255, 255,
                                      int(round(a * 255))), width=1)
        wall.alpha_composite(im)
    # 5. top highlight pill
    hy, hh, ha = p["highlightY"], p["highlightHeight"], p["highlightOpacity"]
    if ha > 0:
        im, dr = layer()
        dr.rounded_rectangle(
            [x0 + p["highlightInset"], y0 + hy,
             x0 + dw - p["highlightInset"], y0 + hy + hh],
            radius=hh // 2,
            fill=(255, 255, 255, int(round(ha * 255))))
        wall.alpha_composite(im)

    if icons and n > 0:
        draw_icons(wall, x0, y0, dw, dh, n, vertical)


# ---------------------------------------------------------------- scenarios
def dock_size(n: int, thickness: int) -> tuple:
    length = n * ICON_EDGE + (n - 1) * SPACING + 2 * MARGIN
    return length, thickness


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(__file__).parent / "previews"))
    args = ap.parse_args()

    props = parse_properties(QML)
    missing = [k for k in REQUIRED if k not in props]
    if missing:
        print(f"FAIL: GlassSurface.qml is missing properties: {missing}")
        sys.exit(1)
    print("parsed GlassSurface.qml constants:")
    for k in REQUIRED:
        print(f"  {k:<16} {props[k]}")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    cell_w, cell_h, scale = 640, 170, 2
    jobs = []  # (filename, label, wallpaper, dock geometry, icons)

    for kind in ("dark", "mid", "light"):
        dw, dh = dock_size(5, 64)
        jobs.append((f"horizontal-5-icons-64px-{kind}.png",
                     f"horizontal / 5 icons / 64 px / {kind} wall",
                     kind, dw, dh, 5, False))
    dw, dh = dock_size(10, 96)
    jobs.append(("horizontal-10-icons-96px-mid.png",
                 "horizontal / 10 icons / 96 px", "mid", dw, dh, 10, False))
    jobs.append(("empty-capsule-64px-mid.png",
                 "empty capsule (S4.1 D3)", "mid", 128, 64, 0, False))
    jobs.append(("vertical-5-icons-64px-dark.png",
                 "vertical / 5 icons / 64 px", "dark", 64, dock_size(5, 64)[0],
                 5, True))

    for fname, label, kind, dw, dh, n, vertical in jobs:
        wall = make_wallpaper(kind, cell_w, cell_h).convert("RGBA")
        draw_surface(wall, (cell_w - dw) // 2, (cell_h - dh) // 2, dw, dh,
                     props, icons=n > 0, n=n, vertical=vertical)
        img = wall.convert("RGB").resize((cell_w * scale, cell_h * scale),
                                         Image.LANCZOS)
        d = ImageDraw.Draw(img)
        d.text((12, 10), label, fill=(255, 255, 255))
        img.save(out / fname)
        # non-blank guard
        g = img.convert("L")
        non_white = 1 - g.histogram()[255] / (g.width * g.height)
        print(f"saved {out / fname} {img.size} non-white {non_white:.3f}")

    print(f"\n{len(jobs)} previews written to {out}")


if __name__ == "__main__":
    main()
