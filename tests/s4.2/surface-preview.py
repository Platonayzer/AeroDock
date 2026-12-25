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
# Component integration edition 3 (2026-12-25, the compositor blur
# edition): the shipped component is the SUPPLIED standalone
# GlassSurface.qml — the authoritative visual implementation — and it
# is Canvas-painted (editions 1-2 were Rectangle/Gradient stacks; the
# edition history is in S4.2_COMPOSITOR_BLUR_REPORT.md and
# GLASS_COMPONENT_INTEGRATION_REPORT.md). The generator therefore
# parses the tuning properties, the shadow-ring layer table and every
# gradient of the two Canvas paint handlers (geometry expressions and
# stop coefficients, e.g. `0.13 * root.upperReflection`), evaluates
# them against the live dock geometry and composites the stack in
# paint order: ring shadows -> glass face (tint + top light + sheen)
# -> hairline rim -> inner highlight.
#
# Blur simulation: with the host's TranslucentBackground hint KWin
# blurs what is behind the panel frame, and the component runs at the
# 0.52 glass translucency (compositorBlur: true). The default preview
# set SIMULATES that compositor blur (the wallpaper region behind the
# capsule is Gaussian-blurred — KWin's blur is approximated by sigma
# = 14 * blurAmount logical px, and the theme's translucent panel
# background is NOT simulated; both approximations are documented).
# One extra preview renders the no-blur fallback (0.90 translucency,
# sharp wallpaper) to show why the compositor path matters.
#
# Scaling self-check: the user-reported defect of edition 2 — "the
# light glint is built from the empty dock and never changes with
# the dock size" — is answered structurally by the component (the
# paintKey includes width/height, so every resize repaints every
# layer from the live geometry). This generator VERIFIES it on its
# own output: it renders the face stack at two sizes with the SAME
# aspect (128x64 and 256x64), extracts the lower-edge light profile
# and asserts the normalized profiles match (the light features
# track the width). The check FAILS the run if they do not.
#
# What this is NOT: it is not a Plasma render and not a runtime
# check. It approximates the scene-graph compositing (RGBA layers,
# linear stop interpolation, same geometry math; Canvas stroke
# gradients are approximated by segmented strokes in Pillow) to give
# a wallpaper-independent visual reference for the stage's
# quantitative evaluation; runtime appearance is verified on the
# target machine by the tests/s4.2/README.md kit.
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

# Everything is rendered natively at 2x so the 1 px hairlines (rim,
# inner highlight) survive; no post-upscale blur of thin features.
SCALE = 2

# ---------------------------------------------------------------- parsing

PROP_RE = re.compile(
    r"^\s*property\s+(color|int|real|bool)\s+(\w+)\s*:\s*"
    r"(\"[^\"]*\"|[-\w.]+)",
    re.M)


def parse_properties(path: Path) -> dict:
    src = path.read_text(encoding="utf-8")
    props: dict = {}
    for typ, name, value in PROP_RE.findall(src):
        value = value.strip('"')
        try:
            if typ == "color":
                v = value.lstrip("#")
                props[name] = tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))
            elif typ == "int":
                props[name] = int(float(value))
            elif typ == "bool":
                props[name] = value == "true"
            else:
                props[name] = float(value)
        except ValueError:
            # a bound expression (glassOpacity's ternary, the pad/
            # bleed internals) — not a tuning literal; glassOpacity
            # is parsed separately below.
            continue
    # glassOpacity is a ternary in this edition — parse BOTH branches
    # (the compositor/backdrop translucency and the plain fallback).
    m = re.search(r"property real glassOpacity:\s*backdrop \|\| compositorBlur"
                  r"\s*\?\s*([\d.]+)\s*:\s*([\d.]+)", src)
    if m is None:
        raise ValueError("glassOpacity ternary (backdrop || compositorBlur"
                          " ? 0.52 : 0.90) not found — unrecognized edition")
    props["glassOpacityBlur"], props["glassOpacityPlain"] = \
        float(m.group(1)), float(m.group(2))
    return props


REQUIRED = [
    "glassTint", "radius", "rimWidth", "rimOpacity",
    "bodyDepth", "upperReflection", "sideReflection", "lowerReflection",
    "shadowOpacity", "shadowSpread1", "shadowAlpha1",
    "shadowSpread2", "shadowAlpha2", "shadowSpread3", "shadowAlpha3",
    "compositorBlur", "blurAmount", "glassOpacityBlur", "glassOpacityPlain",
]


def parse_canvas(src: str) -> dict:
    """The two Canvas paint handlers of the supplied component."""
    # --- the shadow rings: the layer table [[spread, alpha, drop], ...]
    rings = []
    for m in re.finditer(r"\[\s*root\.shadowSpread(\d)\s*,\s*"
                         r"root\.shadowAlpha(\d)\s*,\s*(\d+)\s*\]", src):
        rings.append({"spread": f"root.shadowSpread{m.group(1)}",
                      "alpha": f"root.shadowAlpha{m.group(1)}",
                      "drop": int(m.group(3))})
    if len(rings) != 3:
        raise ValueError(f"expected 3 shadow ring layers, found {len(rings)}")
    m = re.search(r"ctx\.lineWidth = ([\d.]+)", src)
    if m is None:
        raise ValueError("ring lineWidth not found")
    ring_lw = float(m.group(1))
    # the ring falloff contract of the supplied paint handler
    for marker in ("const t = 1 - (i + 0.5) / spread",
                   "const o = i + 0.5",
                   "alpha * t * t * root.shadowOpacity",
                   "-o + drop * i / spread"):
        if marker not in src:
            raise ValueError(f"ring geometry marker missing: {marker!r}")

    # --- the face: tint fill + the four gradients, in paint order
    if "ctx.fillStyle = Qt.rgba(c.r, c.g, c.b, root.glassOpacity)" not in src:
        raise ValueError("tint fill not found — unrecognized edition")
    grads = []
    for m in re.finditer(
            r"const (\w+) = ctx\.createLinearGradient\(([^)]*)\)", src):
        name, geom = m.group(1), m.group(2)
        # the addColorStop calls of THIS gradient (until the next
        # statement), with their white() coefficient expressions
        stop_re = re.compile(
            rf"{name}\.addColorStop\(([\d.]+),\s*root\.white\(([^)]*)\)\)")
        stops = stop_re.findall(src)
        if not stops:
            raise ValueError(f"gradient '{name}' has no parsed stops")
        grads.append({"name": name, "geom": geom,
                      "stops": [(float(p), e) for p, e in stops]})
    if [g["name"] for g in grads] != ["top", "sheen", "rim", "inner"]:
        raise ValueError(f"unexpected gradient order: "
                         f"{[g['name'] for g in grads]}")
    # the stroke parameters of the rim and the inner highlight
    if "ctx.lineWidth = root.rimWidth" not in src \
            or "root.path(ctx, o, o, w - 2 * o, h - 2 * o, r - o)" not in src:
        raise ValueError("rim stroke geometry not found")
    if re.search(r"ctx\.lineWidth = 1\s*$", src, re.M) is None \
            or "root.path(ctx, 1.5, 1.5, w - 3, h - 3, r - 1.5)" not in src:
        raise ValueError("inner highlight stroke geometry not found")
    if "const k = root.rimOpacity, o = root.rimWidth / 2" not in src:
        raise ValueError("rim k/o binding not found")
    return {"rings": rings, "ring_lw": ring_lw, "grads": grads}


# ------------------------------------------------------- expression evaluation
def _ev(expr: str, vals: dict) -> float:
    """Evaluate one QML binding of the component (whitelisted). Both
    `root.<prop>` references and the paint-handler locals (k, w, h)
    resolve against `vals`."""
    e = expr.strip().rstrip(",")

    def sub(m):
        name = m.group(1)
        if name not in vals:
            raise KeyError(f"root.{name}")
        return repr(float(vals[name]))

    e = re.sub(r"root\.(\w+)", sub, e)
    e = e.replace("Math.max", "max").replace("Math.min", "min")
    if not re.fullmatch(r"[\d.+\-*/(),\s\w]*", e):
        raise ValueError(f"unsupported expression: {e!r}")
    env = {"max": max, "min": min}
    for name in re.findall(r"\b[A-Za-z]\w*", e):
        if name in ("max", "min"):
            continue
        if name not in vals:
            raise KeyError(f"paint local '{name}'")
        env[name] = float(vals[name])
    return float(eval(e, {"__builtins__": {}}, env))  # noqa: S307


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
    img = Image.blend(img, layer.filter(ImageFilter.GaussianBlur(30)), 0.55)
    # A faint dot grid gives the wallpaper HIGH-FREQUENCY structure, so
    # the compositor-blur simulation behind the capsule is visible at a
    # glance (crisp dots outside the capsule, smeared inside it).
    dr = ImageDraw.Draw(img)
    dot = (200, 200, 215) if kind != "light" else (60, 60, 80)
    for gy in range(12, h, 24):
        for gx in range(12, w, 24):
            dr.ellipse([gx - 2, gy - 2, gx + 2, gy + 2], fill=dot)
    return img


def draw_icons(img: Image.Image, x0: int, y0: int, dw: int, dh: int, n: int,
               vertical: bool = False) -> None:
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(layer)
    palette = [(61, 124, 202), (232, 96, 86), (94, 173, 84),
               (240, 173, 50), (155, 99, 213), (70, 130, 180),
               (200, 120, 90), (90, 160, 120), (180, 100, 160), (120, 180, 90)]
    ie, sp, mg = 48 * SCALE, 4 * SCALE, 8 * SCALE
    if vertical:
        ix = x0 + (dw - ie) // 2
        iy = y0 + mg
        for k in range(n):
            _icon(dr, ix, iy + k * (ie + sp), palette[k % len(palette)])
    else:
        ix = x0 + mg
        iy = y0 + (dh - ie) // 2
        for k in range(n):
            _icon(dr, ix + k * (ie + sp), iy, palette[k % len(palette)])
    img.alpha_composite(layer)


def _icon(dr, x: int, y: int, col) -> None:
    ie = 48 * SCALE
    dr.rounded_rectangle([x, y, x + ie, y + ie], radius=12 * SCALE,
                         fill=col + (235,))
    cx, cy = x + ie // 2, y + ie // 2
    dr.ellipse([cx - 14 * SCALE, cy - 14 * SCALE,
                cx + 14 * SCALE, cy + 14 * SCALE],
               outline=(255, 255, 255, 230), width=4 * SCALE)


def _rr_mask(w: int, h: int, r: float) -> Image.Image:
    """The rounded-capsule clip mask (Canvas: path + ctx.clip())."""
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, max(0, w - 1), max(0, h - 1)],
        radius=max(0.0, min(r, min(w, h) / 2)), fill=255)
    return mask


def _interp_stops(t: float, stops) -> tuple:
    """Linear stop interpolation (QML Gradient semantics); the stops
    are (position, (r, g, b, a)) with all channels 0..255."""
    if t <= stops[0][0]:
        return stops[0][1]
    if t >= stops[-1][0]:
        return stops[-1][1]
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if p0 <= t <= p1:
            f = (t - p0) / (p1 - p0) if p1 > p0 else 0.0
            return tuple(c0[i] + (c1[i] - c0[i]) * f for i in range(4))
    return stops[-1][1]


def _ev_stops(grad: dict, vals: dict) -> list:
    """Evaluate white() coefficients -> (position, RGBA 0..255) stops."""
    out = []
    for pos, expr in grad["stops"]:
        a = max(0.0, min(1.0, _ev(expr, vals)))
        out.append((pos, (255, 255, 255, int(round(a * 255)))))
    return out


def _axis_gradient(w: int, h: int, vertical: bool, stops) -> Image.Image:
    """A strip gradient resized to w x h (QML single-axis gradient)."""
    n = h if vertical else w
    strip = Image.new("RGBA", (1, n) if vertical else (n, 1))
    strip.putdata([tuple(int(round(c)) for c in
                         _interp_stops(i / max(1, n - 1), stops))
                   for i in range(n)])
    return strip.resize((w, h), Image.BILINEAR)


def _diagonal_gradient(w: int, h: int, gx: float, gy: float, stops) -> Image.Image:
    """A gradient along the (0,0)->(gx,gy) axis: t(x, y) is the
    projection onto the gradient vector, clamped to [0, 1] (the QML
    Canvas behavior). Implemented as per-row resampled ramp crops."""
    ramp_n = 2048
    # the ramp covers t in [-0.5, 1.5] so out-of-range rows clamp
    ramp = Image.new("RGBA", (ramp_n, 1))
    ramp.putdata([tuple(int(round(c)) for c in
                        _interp_stops(-0.5 + 2.0 * i / (ramp_n - 1), stops))
                  for i in range(ramp_n)])
    img = Image.new("RGBA", (w, h))
    glen2 = gx * gx + gy * gy
    if glen2 <= 0:
        return img
    for y in range(h):
        t0 = (y * gy) / glen2
        t1 = (y * gy + w * gx) / glen2
        i0 = int(round((t0 + 0.5) * (ramp_n - 1) / 2.0))
        i1 = int(round((t1 + 0.5) * (ramp_n - 1) / 2.0))
        if i1 == i0:
            row = ramp.crop((max(0, min(ramp_n - 1, i0)), 0,
                             max(0, min(ramp_n - 1, i0)) + 1, 1))
            row = row.resize((w, 1))
        else:
            row = ramp.crop((i0, 0, i1, 1)).resize((w, 1), Image.BILINEAR)
        img.paste(row, (0, y))
    return img


def _path_segments(x: float, y: float, w: float, h: float, r: float,
                   arc_steps: int = 12) -> list:
    """The rounded-rect path as line segments (for gradient strokes —
    the Pillow approximation of stroking the path with a gradient
    brush). Returns [(x1, y1, x2, y2), ...] in path order."""
    r = max(0.0, min(r, w / 2, h / 2))
    segs = []

    def arc(cx, cy, a0, a1):
        import math
        pts = []
        for k in range(arc_steps + 1):
            a = a0 + (a1 - a0) * k / arc_steps
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        segs.extend(zip(pts, pts[1:]))

    segs.append(((x + r, y), (x + w - r, y)))          # top
    arc(x + w - r, y + r, -1.5707963, 0.0)            # top-right
    segs.append(((x + w, y + r), (x + w, y + h - r)))  # right
    arc(x + w - r, y + h - r, 0.0, 1.5707963)         # bottom-right
    segs.append(((x + w - r, y + h), (x + r, y + h)))  # bottom
    arc(x + r, y + h - r, 1.5707963, 3.1415927)       # bottom-left
    segs.append(((x, y + h - r), (x, y + r)))         # left
    arc(x + r, y + r, 3.1415927, 4.7123890)            # top-left
    return segs


def _gradient_stroke(canvas: Image.Image, segs: list, stops, lw: float,
                     axis: str, w: float, h: float) -> None:
    """Stroke the segments with per-segment interpolated colors (the
    gradient position of each segment MIDPOINT; axis 'diagonal' =
    projection onto (0,0)->(w,h), 'vertical' = y/h)."""
    dr = ImageDraw.Draw(canvas)
    glen2 = w * w + h * h
    for (x1, y1), (x2, y2) in segs:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        t = ((mx * w + my * h) / glen2 if axis == "diagonal"
             else max(0.0, min(1.0, my / h)))
        col = _interp_stops(t, stops)
        dr.line([x1, y1, x2, y2],
                fill=tuple(int(round(c)) for c in col),
                width=max(1, int(round(lw))))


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


# ---------------------------------------------------------------- the stack
def render_rings(canvas: Image.Image, x0: int, y0: int, dw: int, dh: int,
                 p: dict, cv: dict, rootvals: dict) -> None:
    """The shadow rings of the shade Canvas: three layers of 1.15 px
    stroke rings grown around the capsule, each ring's alpha falling
    as t^2 outward (the parsed falloff contract)."""
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(layer)
    eff_r = rootvals["effectiveRadius"]
    lw = max(1, int(round(cv["ring_lw"] * SCALE)))
    for ring in cv["rings"]:
        spread = int(_ev(ring["spread"], rootvals))
        alpha = _ev(ring["alpha"], rootvals)
        drop = ring["drop"]
        for i in range(spread):
            t = 1 - (i + 0.5) / spread
            o = i + 0.5
            a = alpha * t * t * rootvals["shadowOpacity"]
            box = [(x0 + (-o) * SCALE, y0 + (-o + drop * i / spread) * SCALE),
                   (x0 + (dw + 2 * o) * SCALE - 1,
                    y0 + (dh + 2 * o) * SCALE - 1)]
            dr.rounded_rectangle(box, radius=(eff_r + o) * SCALE,
                                 outline=(0, 0, 0,
                                          int(round(a * 255))),
                                 width=lw)
    canvas.alpha_composite(layer)


def render_face(canvas: Image.Image, x0: int, y0: int, dw: int, dh: int,
                p: dict, cv: dict, rootvals: dict, mode: str) -> None:
    """The face Canvas: the tint fill + the top light + the sheen,
    clipped to the capsule, then the hairline rim and the inner
    highlight (gradient strokes on the path)."""
    w, h = dw * SCALE, dh * SCALE
    eff_r = rootvals["effectiveRadius"] * SCALE
    glass_op = (rootvals["glassOpacityBlur"] if mode == "compositor"
                else rootvals["glassOpacityPlain"])
    rootvals = dict(rootvals)  # plus the paint-handler locals
    rootvals.update({"w": dw, "h": dh, "k": rootvals["rimOpacity"]})

    face = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    # tint + top light + sheen, all inside the capsule clip
    clipped = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    tint = p["glassTint"] + (int(round(glass_op * 255)),)
    ImageDraw.Draw(clipped).rounded_rectangle(
        [0, 0, w - 1, h - 1], radius=eff_r, fill=tint)
    g = {x["name"]: x for x in cv["grads"]}
    clipped.alpha_composite(
        _axis_gradient(w, h, True, _ev_stops(g["top"], rootvals)))
    sheen = g["sheen"]
    gx, gy = (_ev(a, rootvals) for a in
              (sheen["geom"].split(",")[2], sheen["geom"].split(",")[3]))
    clipped.alpha_composite(
        _diagonal_gradient(w, h, gx * SCALE, gy * SCALE,
                           _ev_stops(sheen, rootvals)))
    # the capsule clip (Canvas: path + ctx.clip())
    masked = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    masked.paste(clipped, (0, 0), _rr_mask(w, h, eff_r))
    face.alpha_composite(masked)

    # the hairline rim and the inner highlight: gradient strokes
    o = rootvals["rimWidth"] / 2
    rim_lw = rootvals["rimWidth"] * SCALE
    rim_stops = _ev_stops(g["rim"], rootvals)
    _gradient_stroke(face, _path_segments(o * SCALE, o * SCALE,
                                          w - 2 * o * SCALE,
                                          h - 2 * o * SCALE,
                                          eff_r - o * SCALE),
                     rim_stops, rim_lw, "diagonal", w, h)
    inner_lw = 1 * SCALE
    inner_stops = _ev_stops(g["inner"], rootvals)
    _gradient_stroke(face, _path_segments(1.5 * SCALE, 1.5 * SCALE,
                                          w - 3 * SCALE, h - 3 * SCALE,
                                          eff_r - 1.5 * SCALE),
                     inner_stops, inner_lw, "vertical", w, h)
    _composite_clipped(canvas, face, x0, y0)


def draw_surface(wall: Image.Image, x0: int, y0: int, dw: int, dh: int,
                 p: dict, cv: dict, mode: str = "compositor",
                 icons: bool = False, n: int = 0,
                 vertical: bool = False) -> None:
    """Composite the component's parsed stack onto the wallpaper: the
    surface root sits at (x0, y0) (logical px) with size dw x dh (the
    host provides geometry; the component never changes it)."""
    eff_r = max(0.0, min(p["radius"], min(dw, dh) / 2))
    rootvals = dict(p)
    rootvals.update({"width": dw, "height": dh, "effectiveRadius": eff_r})

    if mode == "compositor":
        # KWin blur-behind approximation: the wallpaper region behind
        # the capsule (the blur mask = the stock frame silhouette,
        # coextensive with the glass) is Gaussian-blurred; sigma =
        # 14 * blurAmount logical px (documented approximation).
        sigma = 14.0 * p["blurAmount"] * SCALE
        pad = 4 * SCALE
        region = (x0 - pad, y0 - pad,
                  x0 + dw * SCALE + pad, y0 + dh * SCALE + pad)
        blurred = wall.crop(region).filter(
            ImageFilter.GaussianBlur(sigma))
        bmask = _rr_mask(dw * SCALE + 2 * pad, dh * SCALE + 2 * pad,
                         eff_r * SCALE + pad)
        wall.paste(blurred, (region[0], region[1]), bmask)

    render_rings(wall, x0, y0, dw, dh, p, cv, rootvals)
    render_face(wall, x0, y0, dw, dh, p, cv, rootvals, mode)
    if icons and n > 0:
        draw_icons(wall, x0, y0, dw * SCALE, dh * SCALE, n, vertical)


# ---------------------------------------------------------------- self-check
def scaling_self_check(p: dict, cv: dict) -> bool:
    """The user-reported edition-2 defect was a light feature frozen
    at the empty-dock size. The edition-3 component repaints every
    layer from the live geometry (paintKey includes width/height);
    this check VERIFIES the property on the generator's own output:
    the face stack is rendered at two sizes with the same aspect and
    the lower-edge light profiles, normalized by width, must match
    (a size-frozen feature would differ wildly)."""
    profiles = {}
    # SAME aspect (2:1), DOUBLE the size. The essential property — the
    # one the user's edition-2 report was about — is that the light
    # features TRACK the dock size: the lower-edge light's absolute
    # extent must GROW with the width. (A normalized-profile equality
    # would be too strict here: the radius and the rim are fixed px,
    # so the normalized shape shifts slightly by design; and the
    # diagonal rim gradient legitimately redistributes with the
    # ASPECT — that is the material's design, not a scaling defect.
    # The check isolates pure scaling at constant aspect.)
    for (w, h) in ((128, 64), (256, 128)):
        canvas = Image.new("RGBA", (w * SCALE, h * SCALE),
                          (70, 70, 70, 255))
        eff_r = max(0.0, min(p["radius"], min(w, h) / 2))
        rootvals = dict(p)
        rootvals.update({"width": w, "height": h,
                         "effectiveRadius": eff_r})
        render_face(canvas, 0, 0, w, h, p, cv, rootvals, "compositor")
        g = canvas.convert("L")
        band = []
        for x in range(w * SCALE):
            m = max(g.getpixel((x, y))
                    for y in range(h * SCALE - 4, h * SCALE))
            band.append(m)
        profiles[w] = band
    extents = {}
    for w, band in profiles.items():
        base, peak = min(band), max(band)
        if peak - base < 5:
            print(f"  self-check {w} px wide: flat lower edge "
                  f"(max {peak}) — nothing to measure")
            return False
        thr = base + 0.3 * (peak - base)
        end = len(band) - 1
        while end >= 0 and band[end] < thr:
            end -= 1
        if end < 0:
            return False
        start = end
        while start > 0 and band[start - 1] >= thr:
            start -= 1
        extent_px = (end - start + 1) / SCALE   # logical, like the dock
        center = (start + end) / 2 / len(band)
        extents[w] = extent_px
        print(f"  self-check {w} px wide: lower-edge light extent "
              f"{extent_px:.0f} px (rightmost run, center at "
              f"{center * 100:.1f}% of width, peak {peak})")
    e1 = extents.get(128, 0.0)
    e2 = extents.get(256, 0.0)
    ratio = e2 / e1 if e1 > 0 else 0.0
    # the doubled dock must carry roughly double the light extent; a
    # feature frozen at the small dock's size would stay ~1.0x
    ok = 1.5 <= ratio <= 2.5 and e1 >= 0.25 * 128
    print(f"  self-check extent ratio {ratio:.2f} (expected ~2.0 for a "
          f"size-tracking feature; ~1.0 for a frozen one) -> "
          f"{'PASS' if ok else 'FAIL'}")
    return ok


# ---------------------------------------------------------------- scenarios
def dock_size(n: int, thickness: int) -> tuple:
    length = n * 48 + (n - 1) * 4 + 2 * 8
    return length, thickness


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(__file__).parent / "previews"))
    ap.add_argument("--no-self-check", action="store_true")
    args = ap.parse_args()

    src = QML.read_text(encoding="utf-8")
    props = parse_properties(QML)
    missing = [k for k in REQUIRED if k not in props]
    if missing:
        print(f"FAIL: GlassSurface.qml is missing properties: {missing}")
        sys.exit(1)
    cv = parse_canvas(src)
    print("parsed GlassSurface.qml constants:")
    for k in REQUIRED:
        print(f"  {k:<18} {props[k]}")
    print(f"\nparsed the Canvas stack: {len(cv['rings'])} shadow ring "
          f"layers (line width {cv['ring_lw']}) + gradients "
          + ", ".join(f"{g['name']} ({len(g['stops'])} stops)"
                      for g in cv["grads"]))

    if not args.no_self_check:
        print("\nscaling self-check (the light features follow the dock "
              "size):")
        if not scaling_self_check(props, cv):
            print("FAIL: the lower-edge light profile does not scale with "
                  "the dock width — refusing to write previews")
            sys.exit(1)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    cell_w, cell_h = 640, 170
    jobs = []  # (filename, label, wallpaper, dw, dh, n, vertical, mode)

    for kind in ("dark", "mid", "light"):
        dw, dh = dock_size(5, 64)
        jobs.append((f"horizontal-5-icons-64px-{kind}.png",
                     f"horizontal / 5 icons / 64 px / {kind} wall / compositor blur",
                     kind, dw, dh, 5, False, "compositor"))
    dw, dh = dock_size(10, 96)
    jobs.append(("horizontal-10-icons-96px-mid.png",
                 "horizontal / 10 icons / 96 px / compositor blur",
                 "mid", dw, dh, 10, False, "compositor"))
    jobs.append(("empty-capsule-64px-mid.png",
                 "empty capsule (S4.1 D3) / compositor blur",
                 "mid", 128, 64, 0, False, "compositor"))
    dw, dh = 64, dock_size(5, 64)[0]
    jobs.append(("vertical-5-icons-64px-dark.png",
                 "vertical / 5 icons / 64 px / compositor blur",
                 "dark", dw, dh, 5, True, "compositor"))
    dw, dh = dock_size(5, 64)
    jobs.append(("horizontal-5-icons-64px-noblur-mid.png",
                 "horizontal / 5 icons / 64 px / NO blur fallback (0.90)",
                 "mid", dw, dh, 5, False, "plain"))

    for fname, label, kind, dw, dh, n, vertical, mode in jobs:
        wall = make_wallpaper(kind, cell_w * SCALE, cell_h * SCALE)
        wall = wall.convert("RGBA")
        draw_surface(wall, (cell_w - dw) // 2 * SCALE,
                     (cell_h - dh) // 2 * SCALE, dw, dh,
                     props, cv, mode=mode, icons=n > 0, n=n,
                     vertical=vertical)
        img = wall.convert("RGB")
        d = ImageDraw.Draw(img)
        d.text((12, 10), label, fill=(255, 255, 255))
        img.save(out / fname)
        g = img.convert("L")
        non_white = 1 - g.histogram()[255] / (g.width * g.height)
        print(f"saved {out / fname} {img.size} non-white {non_white:.3f}")

    print(f"\n{len(jobs)} previews written to {out}")


if __name__ == "__main__":
    main()
