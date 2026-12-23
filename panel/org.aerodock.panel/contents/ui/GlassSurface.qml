/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later

    AeroDock — Liquid Glass surface (stage S4.2, the S4 research § 4.3
    Option A: the self-contained layered surface).

    What this component is: the dock's own visual background — a dark,
    semi-transparent "liquid glass" capsule drawn as a small stack of
    FLAT, uniformly translucent QML primitives (Rectangle fill, border
    and radius only). It replaces the S2/S3 single-Rectangle background
    (`dockBackground`) and follows the SAME geometry: the instance is
    anchored to fill the containment, the radius keeps the accepted S2
    clamp (cornerRadius capped at half the shorter edge), and nothing
    here sizes, positions or configures the panel — Plasma owns the
    window, the S4.1 ladder owns the content sizing, this file only
    paints behind the content.

    Why there is NO real background blur (the decisive, verified fact):
    with `Plasmoid.backgroundHints: NoBackground` (the S2.4 contract),
    plasmashell's PanelView::updateMask() explicitly DISABLES blur and
    background contrast behind the panel window (KWindowEffects::
    enableBlurBehind(this, false) — plasma-workspace 6.8.4
    shell/panelview.cpp:1378-1382, re-verified for 6.7.5; the four shell
    background FrameSvgItems also get an empty imagePath on this hint),
    and the blur mask is the shell's own panelMask — no QML channel of
    this containment can re-enable it. The perceived glass therefore
    comes from translucency + layered detail, exactly as the research's
    Option A prescribes; the translucency is the documented fallback the
    S4.2 brief sanctioned for this case. The only real-blur route
    (Option B: drop NoBackground, accept the theme background + the
    theme-mask blur + global KWin blur strength) stays a user-gated
    experiment, NOT part of this stage (plan § S4.2 exclusions).

    The layer stack (bottom -> top; every layer is one static scene
    graph node — rasterized once per size change, zero per-frame cost,
    no shaders, no layers, no timers, no effects):

      1. shadow   — three concentric border-only rounded rectangles,
                    grown around the capsule by 3/7/14 px at
                    16/10/5 % black: a stepped alpha falloff ring (the
                    research § 9-3 interpretation: the falloff is the
                    shadow's inherent softness, not a color gradient).
                    The rings paint OUTSIDE this item's bounds, into the
                    native 8 px ring of transparent window space around
                    a floating containment (views/Panel.qml insets the
                    containment by the fixed floating paddings and clips
                    nothing); on a non-floating edge they simply clip at
                    the window edge — graceful degradation, no layout
                    impact. The rings are border-ONLY rectangles (fill
                    transparent), so the surface interior is never
                    darkened by its own shadow. The theme's native
                    PanelShadows window shadow may coexist (updateShadows
                    runs regardless of backgroundHints) — kit row V4.
      2. base     — the translucent dark fill.
      3. outline  — 1 px light border on the base edge: the thin,
                    low-contrast rim that separates the glass from any
                    wallpaper (the accepted S2 value family, 12 -> 13 %).
      4. glow     — a 1 px light line inset by 2 px: the "barely
                    noticeable" inner light.
      5. highlight — a 2 px light pill line just under the top edge:
                    the specular reflection cue (uniform alpha — no
                    gradient; light reads as coming from above in BOTH
                    orientations, so it stays on the top edge for
                    vertical panels too).

    Tuning: every visual parameter below is a named property with the
    AeroDock default — the single tuning point the plan § S4.2 asks for
    (values from the research § 4.3.4 ranges, chosen by the stage's
    quantitative preview evaluation — tests/s4.2/surface-preview.py
    re-renders this exact stack from THIS file's parsed constants; the
    final visual sign-off is the user's kit row V6). No user-facing
    settings exist before S4.6.
*/

import QtQuick

Item {
    id: glassSurface

    // ---- Tuning constants (research § 4.3.4; the ONE tuning point) ------
    // Overridable at instantiation; defaults are the S4.2 stage values.
    // Range notes cite the research's candidate ranges.
    property color surfaceColor: "#14171d"  // deep neutral dark (fill hue)
    property real surfaceOpacity: 0.72       // fill alpha, 0.60–0.85
    property int cornerRadius: 16            // px, 14–20; kept from S2
    property int outlineWidth: 1              // px
    property real outlineOpacity: 0.13       // light rim, 0.08–0.16
    property int glowInset: 2                 // px inside the outline
    property real glowOpacity: 0.07           // inner light, 0.06–0.14
    property int highlightInset: 16           // px, horizontal (≈ radius)
    property int highlightY: 4                // px below the top edge
    property int highlightHeight: 2           // px
    property real highlightOpacity: 0.16      // specular line, 0.10–0.25
    property int shadowGrowNear: 3            // px ring growth, innermost
    property real shadowAlphaNear: 0.16       // ring alpha, innermost
    property int shadowGrowMid: 7             // px ring growth
    property real shadowAlphaMid: 0.10        // ring alpha
    property int shadowGrowFar: 14            // px ring growth, outermost
    property real shadowAlphaFar: 0.05        // ring alpha, outermost

    // The effective radius — the accepted S2 clamp: never more than
    // half the shorter edge (a full pill on thin/capsule geometries),
    // computed from THIS item's actual size (which follows the dock).
    readonly property int effRadius:
        Math.min(cornerRadius, Math.min(width, height) / 2)

    // ---- 1. Shadow: concentric border-only rings (grown, not offset) ---
    // Border-only rectangles (transparent fill): the stroke of a rect
    // grown by G with border.width G hugs the capsule edge OUTSIDE it,
    // so the interior is never darkened by the shadow itself. Each
    // ring's radius grows with its size so the falloff stays round.
    Rectangle {
        anchors.centerIn: parent
        width: parent.width + 2 * glassSurface.shadowGrowFar
        height: parent.height + 2 * glassSurface.shadowGrowFar
        radius: glassSurface.effRadius + glassSurface.shadowGrowFar
        color: "transparent"
        border.width: glassSurface.shadowGrowFar
        border.color: Qt.rgba(0, 0, 0, glassSurface.shadowAlphaFar)
    }
    Rectangle {
        anchors.centerIn: parent
        width: parent.width + 2 * glassSurface.shadowGrowMid
        height: parent.height + 2 * glassSurface.shadowGrowMid
        radius: glassSurface.effRadius + glassSurface.shadowGrowMid
        color: "transparent"
        border.width: glassSurface.shadowGrowMid
        border.color: Qt.rgba(0, 0, 0, glassSurface.shadowAlphaMid)
    }
    Rectangle {
        anchors.centerIn: parent
        width: parent.width + 2 * glassSurface.shadowGrowNear
        height: parent.height + 2 * glassSurface.shadowGrowNear
        radius: glassSurface.effRadius + glassSurface.shadowGrowNear
        color: "transparent"
        border.width: glassSurface.shadowGrowNear
        border.color: Qt.rgba(0, 0, 0, glassSurface.shadowAlphaNear)
    }

    // ---- 2. Base fill -----------------------------------------------------
    // The translucent dark glass. Qt.rgba keeps the color and the alpha
    // separately tunable (surfaceColor / surfaceOpacity).
    Rectangle {
        anchors.fill: parent

        radius: glassSurface.effRadius
        color: Qt.rgba(glassSurface.surfaceColor.r,
                       glassSurface.surfaceColor.g,
                       glassSurface.surfaceColor.b,
                       glassSurface.surfaceOpacity)
    }

    // ---- 3. Outline: the 1 px light rim on the base edge -----------------
    Rectangle {
        anchors.fill: parent

        radius: glassSurface.effRadius
        color: "transparent"
        border.width: glassSurface.outlineWidth
        border.color: Qt.rgba(1, 1, 1, glassSurface.outlineOpacity)
    }

    // ---- 4. Inner glow: the 1 px inset light line ------------------------
    Rectangle {
        anchors.fill: parent
        anchors.margins: glassSurface.glowInset

        radius: Math.max(0, glassSurface.effRadius - glassSurface.glowInset)
        color: "transparent"
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, glassSurface.glowOpacity)
    }

    // ---- 5. Highlight: the 2 px specular pill under the top edge ---------
    // A uniform-alpha light line — the reflection cue without a gradient.
    // It stays on the TOP edge for vertical panels too (the light reads
    // as coming from above regardless of the panel's edge).
    Rectangle {
        anchors.top: parent.top
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.topMargin: glassSurface.highlightY

        width: parent.width - 2 * glassSurface.highlightInset
        height: glassSurface.highlightHeight
        radius: glassSurface.highlightHeight / 2

        color: Qt.rgba(1, 1, 1, glassSurface.highlightOpacity)
    }
}
