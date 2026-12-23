/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later

    AeroDock — Liquid Glass surface (stage S4.2, research § 4.3
    Option A; SECOND edition, the visual refinement of 2026-12-23).

    WHY THE REDESIGN. The first edition drew the glass as a framed
    object: a 1 px light outline ON the silhouette, a second 1 px
    light line 2 px INSIDE it (the "inner glow"), a floating 2 px
    highlight pill 4 px below the top edge, and a three-ring shadow
    whose per-ring alpha steps (0.16/0.10 jumps) read as extra
    contours. Around the capsule the eye therefore saw a light line,
    a dark band and another light line — the reported "triple
    outline" — plus a separate horizontal stripe at the top. All four
    sources were in this file (Plasma contributed nothing: at
    NoBackground the shell's four background FrameSvgItems get an
    empty imagePath, and nothing in views/Panel.qml clips or strokes
    the containment).

    THE MEASURED TARGET. The reference screenshot was analyzed
    numerically (row/column luminance profiles). Its material is a
    LIGHTER translucent tint, not a near-black slab: over a dark
    wallpaper (L ~15) the surface reads L ~41, over a bright streak
    (L ~110) it reads L ~54 — a spread that pins the fill at
    ≈ L45 tint × ≈ 0.85 alpha. Its only line is a 1 px lit rim
    exactly ON the top boundary (L ≈ 115); the sides have no rim
    (silhouette contrast alone). Its vertical profile is a ~16 px
    darker band under the top edge, then a smooth ramp (~1 L/px)
    into a brighter body (L ~57) — depth WITHOUT gradients and
    without internal lines.

    THIS EDITION (all flat, uniformly translucent QML primitives;
    no gradients, no shaders, no layers, no effects, no timers):

      1. shadow  — four border-only rounded rectangles grown around
                   the capsule by 2/5/9/16 px at 4.0/3.5/3.0/2.0 %
                   black. The per-ring alphas are deliberately tiny
                   so each step of the cumulative falloff (max
                   Δα 0.04 ≈ ΔL 4-5 on a bright wallpaper, invisible
                   on dark ones) no longer reads as a contour line;
                   the four together form ONE soft contact-shadow
                   halo (total α 0.125 at the edge). Border-only
                   rects (transparent fill): the interior is never
                   darkened by its own shadow. The rings paint into
                   the native 8 px floating window ring (nothing
                   clips them there); on non-floating edges they
                   clip at the window edge — graceful degradation.
      2. base    — ONE translucent fill, #272a30 @ 0.84: the
                   measured reference material (a medium-dark slate,
                   clearly distinct from any wallpaper, the desktop
                   subtly visible through it — the wallpaper's own
                   brightness variations show as gentle depth).
      3. washes  — five bottom-anchored full-width rounded rects
                   (top margins 13/20/27/34/42 px, each white at
                   1.0 %): a staircased approximation of the
                   reference's depth — a darker band under the top
                   edge brightening gently into the body. Every step
                   is ΔL ≈ 2 (far below the line-reading threshold),
                   and the total ramp (+11 L) was tuned so the body
                   stays distinct even over mid-tone wallpapers. The
                   washes carry the capsule's own radius, so their
                   side and bottom arcs coincide with the silhouette
                   — they add NO side or bottom boundaries, only the
                   soft horizontal steps of the ramp.
      4. rim     — ONE 1 px light line exactly ON the top boundary
                   (spanning the straight edge between the corner
                   arcs): the reference's lit edge, the single
                   unified boundary treatment. It is not a floating
                   stripe; set rimOpacity to 0 to remove it entirely.

    Why there is still NO real background blur (unchanged, verified):
    with `backgroundHints: NoBackground` (the S2.4 contract),
    PanelView::updateMask() explicitly DISABLES blur and background
    contrast behind the panel window (KWindowEffects::
    enableBlurBehind(this, false) — plasma-workspace 6.8.4
    shell/panelview.cpp:1378-1382, re-verified against 6.7.5), and
    the blur mask is the shell's own panelMask — no QML channel of
    this containment can re-enable it. The glass look comes from the
    material above; the translucency is the documented fallback.

    Tuning: every visual parameter below is a named property with
    the AeroDock default — the ONE tuning point (plan § S4.2).
    Values were chosen from the reference measurements and the
    quantitative preview evaluation; tests/s4.2/surface-preview.py
    re-renders this exact stack from THIS file's parsed constants,
    and the final visual sign-off is the user's kit row V6. No
    user-facing settings exist before S4.6.
*/

import QtQuick

Item {
    id: glassSurface

    // ---- Tuning constants (the ONE tuning point) -------------------------
    // Overridable at instantiation; defaults are the S4.2 refined values
    // (measured from the reference screenshot; ranges in brackets).
    property color surfaceColor: "#272a30"  // the glass tint (L ≈ 42)
    property real surfaceOpacity: 0.84      // fill alpha [0.60-0.90]
    property int cornerRadius: 16           // px, the S2 radius (14-20)
    property int rimWidth: 1                // px, the top-edge lit rim
    property real rimOpacity: 0.30          // rim alpha [0.10-0.40]
    property int rimInset: 16               // px, rim horizontal inset (≈ radius)
    property real washAlpha: 0.010          // per-wash step [0.005-0.03]
    property int washTop1: 13               // px, ramp step boundaries
    property int washTop2: 20
    property int washTop3: 27
    property int washTop4: 34
    property int washTop5: 42
    property int shadowGrow1: 2             // px, innermost contact ring
    property real shadowAlpha1: 0.040
    property int shadowGrow2: 5
    property real shadowAlpha2: 0.035
    property int shadowGrow3: 9
    property real shadowAlpha3: 0.030
    property int shadowGrow4: 16            // px, outermost ring
    property real shadowAlpha4: 0.020

    // The effective radius — the accepted S2 clamp: never more than
    // half the shorter edge (a full pill on thin/capsule geometries),
    // computed from THIS item's actual size (which follows the dock).
    readonly property int effRadius:
        Math.min(cornerRadius, Math.min(width, height) / 2)

    // ---- 1. Shadow: four soft border-only rings (grown, not offset) ------
    // Border-only rectangles (transparent fill): the stroke of a rect
    // grown by G with border.width G hugs the capsule edge OUTSIDE it,
    // so the interior is never darkened by the shadow itself. Tiny
    // per-ring alphas keep every cumulative step below line-reading
    // contrast: the four rings read as ONE soft halo, not frames.
    Rectangle {
        anchors.centerIn: parent
        width: parent.width + 2 * glassSurface.shadowGrow4
        height: parent.height + 2 * glassSurface.shadowGrow4
        radius: glassSurface.effRadius + glassSurface.shadowGrow4
        color: "transparent"
        border.width: glassSurface.shadowGrow4
        border.color: Qt.rgba(0, 0, 0, glassSurface.shadowAlpha4)
    }
    Rectangle {
        anchors.centerIn: parent
        width: parent.width + 2 * glassSurface.shadowGrow3
        height: parent.height + 2 * glassSurface.shadowGrow3
        radius: glassSurface.effRadius + glassSurface.shadowGrow3
        color: "transparent"
        border.width: glassSurface.shadowGrow3
        border.color: Qt.rgba(0, 0, 0, glassSurface.shadowAlpha3)
    }
    Rectangle {
        anchors.centerIn: parent
        width: parent.width + 2 * glassSurface.shadowGrow2
        height: parent.height + 2 * glassSurface.shadowGrow2
        radius: glassSurface.effRadius + glassSurface.shadowGrow2
        color: "transparent"
        border.width: glassSurface.shadowGrow2
        border.color: Qt.rgba(0, 0, 0, glassSurface.shadowAlpha2)
    }
    Rectangle {
        anchors.centerIn: parent
        width: parent.width + 2 * glassSurface.shadowGrow1
        height: parent.height + 2 * glassSurface.shadowGrow1
        radius: glassSurface.effRadius + glassSurface.shadowGrow1
        color: "transparent"
        border.width: glassSurface.shadowGrow1
        border.color: Qt.rgba(0, 0, 0, glassSurface.shadowAlpha1)
    }

    // ---- 2. Base fill: the ONE translucent material ----------------------
    // The measured reference tint: a medium-dark slate, lighter than
    // the first edition's near-black, so the glass reads as material
    // with depth instead of a slab. Qt.rgba keeps color and alpha
    // separately tunable (surfaceColor / surfaceOpacity).
    Rectangle {
        anchors.fill: parent

        radius: glassSurface.effRadius
        color: Qt.rgba(glassSurface.surfaceColor.r,
                       glassSurface.surfaceColor.g,
                       glassSurface.surfaceColor.b,
                       glassSurface.surfaceOpacity)
    }

    // ---- 3. The wash stack: the vertical depth ramp ----------------------
    // Five bottom-anchored full-width rounded rects, each one step
    // (washAlpha) brighter: a darker band under the top edge that
    // ramps smoothly into a brighter body — the reference's depth
    // profile, staircased at ΔL ≈ 3-4 per step (no gradient, and no
    // step ever reads as a line at normal viewing distance). Each
    // wash carries the capsule's own radius, so its side and bottom
    // arcs coincide with the silhouette — no side or bottom
    // boundaries are added. The radius is clamped by the wash's own
    // height for very thin docks (never exceeds half the height).
    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.topMargin: glassSurface.washTop1
        radius: Math.min(glassSurface.effRadius, height / 2)
        color: Qt.rgba(1, 1, 1, glassSurface.washAlpha)
    }
    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.topMargin: glassSurface.washTop2
        radius: Math.min(glassSurface.effRadius, height / 2)
        color: Qt.rgba(1, 1, 1, glassSurface.washAlpha)
    }
    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.topMargin: glassSurface.washTop3
        radius: Math.min(glassSurface.effRadius, height / 2)
        color: Qt.rgba(1, 1, 1, glassSurface.washAlpha)
    }
    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.topMargin: glassSurface.washTop4
        radius: Math.min(glassSurface.effRadius, height / 2)
        color: Qt.rgba(1, 1, 1, glassSurface.washAlpha)
    }
    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.topMargin: glassSurface.washTop5
        radius: Math.min(glassSurface.effRadius, height / 2)
        color: Qt.rgba(1, 1, 1, glassSurface.washAlpha)
    }

    // ---- 4. The rim: ONE lit line on the top boundary --------------------
    // The reference's only line: a 1 px light edge exactly ON the
    // boundary (spanning the straight top edge between the corner
    // arcs), not a floating stripe. Together with the fill edge and
    // the soft shadow it forms the single unified boundary. It stays
    // on the top edge for vertical panels too (light reads as coming
    // from above in both orientations). rimOpacity 0 removes it.
    Rectangle {
        anchors.top: parent.top
        anchors.horizontalCenter: parent.horizontalCenter

        width: parent.width - 2 * glassSurface.rimInset
        height: glassSurface.rimWidth

        color: Qt.rgba(1, 1, 1, glassSurface.rimOpacity)
    }
}
