#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-2.0-or-later
#
# [AERODOCK-S4.2]
#
# AeroDock — S4.2 surface preview generator (authoring / design aid).
#
# Re-renders the EXACT layer stack of contents/ui/GlassSurface.qml by
# PARSING the shipped QML file (single source of truth: the previews
# can never drift from the implementation — the same discipline as
# tests/s4.1/ladder-equality.mjs reading ladderFit out of main.qml).
#
# Component integration edition 2 (2026-12-24, the glossy / viscous
# material): the stack is the SUPPLIED standalone component's — the
# authoritative visual implementation. The generator parses not only
# the tuning properties but EVERY Rectangle layer of the component
# (geometry bindings, anchors, border, gradient stops, rotation,
# opacity) and composites them in declaration order, so the previews
# follow the multi-stop gradient glass body, the three curved
# reflections, the rim and the lower-edge glint automatically. The
# first component edition's flat plate and the earlier framed look /
# wash ramp are all superseded (see GLASS_COMPONENT_INTEGRATION_
# REPORT.md).
#
# What this is NOT: it is not a Plasma render and not a runtime check.
# It approximates the scene-graph compositing (RGBA layers, linear
# stop interpolation, same geometry math; QML border semantics are
# approximated by Pillow outlines) to give a wallpaper-independent
# visual reference for the stage's quantitative evaluation and for
# the user's V6 tuning discussion; runtime appearance is verified on
# the target machine by the tests/s4.2/README.md kit.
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

from PIL import Image, ImageChops, ImageDraw, ImageFilter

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
    "glassTint", "glassOpacity", "radius",
    "rimWidth", "rimOpacity",
    "bodyDepth", "upperReflection", "sideReflection", "lowerReflection",
    "shadowOpacity", "shadowSpread1", "shadowAlpha1",
    "shadowSpread2", "shadowAlpha2", "shadowSpread3", "shadowAlpha3",
]
# NOTE: glassTint is parsed (and pinned by validate.py) but the body
# colors of the glossy edition come from the component's gradient
# stops, which the renderer below parses too.

# The geometry constants mirrored from main.qml (S2/S4.1, for realism only)
ICON_EDGE, SPACING, MARGIN = 48, 4, 8


# ---------------------------------------------------------------- layer parsing
def _rect_blocks(src: str) -> list:
    """Every `Rectangle { ... }` block (balanced braces), file order."""
    blocks, idx = [], 0
    while True:
        start = src.find("Rectangle {", idx)
        if start == -1:
            return blocks
        depth, k, opened = 0, src.find("{", start), False
        while k < len(src):
            if src[k] == "{":
                depth, opened = depth + 1, True
            elif src[k] == "}":
                depth -= 1
                if opened and depth == 0:
                    blocks.append(src[start:k + 1])
                    idx = k + 1
                    break
            k += 1
        else:  # pragma: no cover — unbalanced file
            return blocks


STOP_RE = re.compile(
    r"GradientStop\s*\{\s*position:\s*([\d.]+)\s*;\s*"
    r"color:\s*Qt\.rgba\(([^)]*)\)\s*\}")


def parse_layers(path: Path) -> list:
    """The component's Rectangle stack, in declaration (paint) order."""
    src = path.read_text(encoding="utf-8")
    layers = []
    for b in _rect_blocks(src):
        lay = {"fill": "anchors.fill: parent" in b,
               "centerin": "anchors.centerIn: parent" in b,
               "transparent_fill":
                   re.search(r'^\s*color:\s*"transparent"', b, re.M)
                   is not None}
        for key in ("width", "height", "x", "y", "radius",
                    "rotation", "opacity"):
            m = re.search(rf"^\s*{key}:\s*(.+)$", b, re.M)
            lay[key] = m.group(1).strip() if m else None
        m = re.search(r"^\s*border\.width:\s*(.+)$", b, re.M)
        lay["border_width"] = m.group(1).strip() if m else None
        m = re.search(r"border\.color:\s*Qt\.rgba\(([^)]*)\)", b)
        lay["border_color"] = m.group(1) if m else None
        m = re.search(r"orientation:\s*Gradient\.(\w+)", b)
        lay["orient"] = m.group(1) if m else None
        # stops stay RAW (args may be expressions like
        # "root.glassOpacity * 0.48"); they are evaluated per-render
        # in draw_surface, where root geometry is known
        lay["stops"] = [(float(p), args) for p, args in STOP_RE.findall(b)]
        layers.append(lay)
    return layers


# ------------------------------------------------------- expression evaluation
def _ev(expr: str, rootvals: dict, extra: dict | None = None) -> float:
    """Evaluate one QML binding of the component (whitelisted)."""
    e = expr.strip().rstrip(",")

    def sub(m):
        name = m.group(1)
        if name not in rootvals:
            raise KeyError(f"root.{name}")
        return repr(float(rootvals[name]))

    e = re.sub(r"root\.(\w+)", sub, e)
    e = e.replace("Math.max", "max").replace("Math.min", "min")
    if not re.fullmatch(r"[\d.+\-*/(),\s\w]*", e):
        raise ValueError(f"unsupported expression: {e!r}")
    env = {"max": max, "min": min}
    if extra:
        env.update(extra)
    return float(eval(e, {"__builtins__": {}}, env))  # noqa: S307


def _rgba(args: str, rootvals: dict, extra: dict | None = None):
    vals = [_ev(a, rootvals, extra) for a in args.split(",")]
    return tuple(vals)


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


def _composite_clipped(canvas: Image.Image, layer: Image.Image,
                       x: float, y: float) -> None:
    """alpha_composite that tolerates layers crossing the canvas edge."""
    x, y = int(round(x)), int(round(y))
    sx, sy = max(0, -x), max(0, -y)
    ex = min(layer.width, canvas.width - x)
    ey = min(layer.height, canvas.height - y)
    if ex <= sx or ey <= sy:
        return
    canvas.alpha_composite(layer.crop((sx, sy, ex, ey)), (x + sx, y + sy))


def _interp_stops(t: float, stops) -> tuple:
    if t <= stops[0][0]:
        return stops[0][1]
    if t >= stops[-1][0]:
        return stops[-1][1]
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if p0 <= t <= p1:
            f = (t - p0) / (p1 - p0) if p1 > p0 else 0.0
            return tuple(c0[i] + (c1[i] - c0[i]) * f for i in range(4))
    return stops[-1][1]


def _gradient_layer(w: int, h: int, orient: str, stops, radius: float,
                    opacity: float, rotation: float) -> Image.Image:
    """One gradient Rectangle: stop-interpolated strip -> rounded mask
    -> opacity -> rotation around the item center (QML semantics)."""
    n = h if orient == "Vertical" else w
    strip = Image.new("RGBA", (1, n) if orient == "Vertical" else (n, 1))
    strip.putdata([tuple(int(round(c * 255))
                         for c in _interp_stops(i / max(1, n - 1), stops))
                   for i in range(n)])
    img = strip.resize((w, h), Image.BILINEAR)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, max(0, w - 1), max(0, h - 1)],
        radius=max(0.0, min(radius, min(w, h) / 2)), fill=255)
    alpha = ImageChops.multiply(img.getchannel("A"), mask)
    if opacity < 1.0:
        alpha = alpha.point(lambda v: int(round(v * opacity)))
    img.putalpha(alpha)
    if rotation:
        img = img.rotate(-rotation, resample=Image.BICUBIC, expand=True)
    return img


def _border_layer(w: int, h: int, radius: float, bw: float,
                  color: tuple) -> Image.Image:
    im = Image.new("RGBA", (max(1, w), max(1, h)), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle(
        [0, 0, max(0, w - 1), max(0, h - 1)],
        radius=max(0.0, min(radius, min(w, h) / 2)),
        outline=tuple(int(round(c * 255)) for c in color),
        width=max(1, int(round(bw))))
    return im


def draw_surface(wall: Image.Image, x0: int, y0: int, dw: int, dh: int,
                 p: dict, layers: list, icons: bool = False, n: int = 0,
                 vertical: bool = False) -> None:
    """Composite the component's parsed Rectangle stack onto the
    wallpaper: the surface root sits at (x0, y0) with size dw x dh
    (the host provides geometry; the component never changes it)."""
    eff_r = max(0.0, min(p["radius"], min(dw, dh) / 2))
    rootvals = dict(p)                      # root.<prop> substitutions
    rootvals.update({"width": dw, "height": dh,
                     "effectiveRadius": eff_r})

    for lay in layers:
        # geometry: anchors first, then the parsed bindings
        if lay["fill"]:
            w, h, x, y = dw, dh, 0.0, 0.0
        else:
            w = _ev(lay["width"], rootvals) if lay["width"] else dw
            h = _ev(lay["height"], rootvals) if lay["height"] else dh
            if lay["centerin"]:
                x, y = (dw - w) / 2, (dh - h) / 2
            else:
                x = _ev(lay["x"], rootvals) if lay["x"] else 0.0
                y = _ev(lay["y"], rootvals) if lay["y"] else 0.0
        own = {"width": w, "height": h}     # bare width/height bindings
        r = _ev(lay["radius"], rootvals, own) if lay["radius"] else 0.0
        op = _ev(lay["opacity"], rootvals) if lay["opacity"] else 1.0
        rot = _ev(lay["rotation"], rootvals) if lay["rotation"] else 0.0

        if lay["stops"]:                    # gradient layer
            stops = [(pos, tuple(_ev(a, rootvals) for a in args.split(",")))
                     for pos, args in lay["stops"]]
            img = _gradient_layer(int(round(w)), int(round(h)),
                                  lay["orient"] or "Vertical",
                                  stops, r, op, rot)
            _composite_clipped(
                wall, img,
                x0 + x + w / 2 - img.width / 2, y0 + y + h / 2 - img.height / 2)
        elif lay["border_color"]:           # border-only layer (bands, rim)
            bw = _ev(lay["border_width"], rootvals) if lay["border_width"] else 0.0
            col = _rgba(lay["border_color"], rootvals)
            if op < 1.0:
                col = (col[0], col[1], col[2], col[3] * op)
            _composite_clipped(wall, _border_layer(int(round(w)),
                                                   int(round(h)), r, bw, col),
                               x0 + x, y0 + y)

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

    layers = parse_layers(QML)
    kinds = []
    for lay in layers:
        if lay["stops"] and lay["fill"]:
            kinds.append("glass body (multi-stop gradient)")
        elif lay["stops"] and lay["orient"] == "Horizontal":
            kinds.append("lower-edge glint (horizontal fade)")
        elif lay["stops"] and lay["rotation"]:
            kinds.append(f"curved reflection (rot {lay['rotation']})")
        elif lay["stops"]:
            kinds.append("lower bounce reflection (gradient)")
        elif lay["border_color"] and lay["centerin"]:
            kinds.append("shadow band")
        elif lay["border_color"]:
            kinds.append("rim (single contour)")
        else:
            kinds.append("layer")
    print(f"\nparsed {len(layers)} Rectangle layers (paint order):")
    for i, k in enumerate(kinds):
        print(f"  {i + 1}. {k}")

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
                     props, layers, icons=n > 0, n=n, vertical=vertical)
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
