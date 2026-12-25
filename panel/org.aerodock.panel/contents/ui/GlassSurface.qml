/*
    SPDX-License-Identifier: GPL-3.0-or-later

    AeroDock Glass Surface: dark frosted glass with a hairline rim.

    Blur, two ways:
      compositorBlur: true  - the host has KWin blur-behind enabled
      backdrop: someItem    - the background is an Item in the same window
                              (never an ancestor of this one); call
                              refresh() when it changes or the dock moves
    With neither, the glass stays nearly opaque.
*/

import QtQuick
import QtQuick.Effects

Item {
    id: root

    implicitWidth: 320
    implicitHeight: 76

    property Item backdrop: null
    property bool compositorBlur: false
    property real blurAmount: 1.0

    property color glassTint: "#101012"
    property real glassOpacity: backdrop || compositorBlur ? 0.52 : 0.90
    property real radius: 24

    property real rimOpacity: 0.50
    property real rimWidth: 1.0

    property real bodyDepth: 1.0
    property real upperReflection: 1.0
    property real lowerReflection: 1.0
    property real sideReflection: 1.0
    property real frost: 0.0             // kept for compatibility, unused

    property real shadowOpacity: 1.0
    property real shadowAlpha1: 0.20
    property real shadowAlpha2: 0.14
    property real shadowAlpha3: 0.05
    property int shadowSpread1: 4
    property int shadowSpread2: 14
    property int shadowSpread3: 28

    readonly property real effectiveRadius:
        Math.max(0, Math.min(radius, Math.min(width, height) / 2))
    readonly property int bleed: 48      // extra backdrop, so blur has no dark edges
    readonly property int pad: Math.max(shadowSpread1, shadowSpread2, shadowSpread3) + 6

    readonly property string paintKey: [width, height, glassTint, glassOpacity,
        effectiveRadius, rimOpacity, rimWidth, bodyDepth, upperReflection,
        lowerReflection, sideReflection, shadowOpacity, shadowAlpha1,
        shadowAlpha2, shadowAlpha3, shadowSpread1, shadowSpread2,
        shadowSpread3].join()
    onPaintKeyChanged: { shade.requestPaint(); face.requestPaint() }

    function refresh() {
        if (!backdrop)
            return
        const p = root.mapToItem(backdrop, 0, 0)
        grab.sourceRect = Qt.rect(p.x - bleed, p.y - bleed,
                                  width + 2 * bleed, height + 2 * bleed)
        grab.scheduleUpdate()
    }
    onBackdropChanged: Qt.callLater(refresh)
    onXChanged: Qt.callLater(refresh)
    onYChanged: Qt.callLater(refresh)
    onWidthChanged: Qt.callLater(refresh)
    onHeightChanged: Qt.callLater(refresh)
    Component.onCompleted: Qt.callLater(refresh)

    function path(ctx, x, y, w, h, r) {
        r = Math.max(0, Math.min(r, w / 2, h / 2))
        ctx.beginPath()
        ctx.moveTo(x + r, y)
        ctx.arcTo(x + w, y, x + w, y + h, r)
        ctx.arcTo(x + w, y + h, x, y + h, r)
        ctx.arcTo(x, y + h, x, y, r)
        ctx.arcTo(x, y, x + w, y, r)
        ctx.closePath()
    }

    function white(a) {
        return "rgba(255,255,255," + Math.max(0, Math.min(1, a)).toFixed(4) + ")"
    }

    // Shadow: smooth rings strictly outside the glass
    Canvas {
        id: shade
        x: -root.pad
        y: -root.pad
        width: root.width + 2 * root.pad
        height: root.height + 2 * root.pad
        onPaint: {
            const ctx = getContext("2d")
            ctx.reset()
            ctx.translate(root.pad, root.pad)
            const layers = [[root.shadowSpread3, root.shadowAlpha3, 6],
                            [root.shadowSpread2, root.shadowAlpha2, 3],
                            [root.shadowSpread1, root.shadowAlpha1, 1]]
            for (const [spread, alpha, drop] of layers) {
                for (let i = 0; i < spread; ++i) {
                    const t = 1 - (i + 0.5) / spread
                    const o = i + 0.5
                    root.path(ctx, -o, -o + drop * i / spread, root.width + 2 * o,
                              root.height + 2 * o, root.effectiveRadius + o)
                    ctx.lineWidth = 1.15
                    ctx.strokeStyle = "rgba(0,0,0,"
                        + (alpha * t * t * root.shadowOpacity).toFixed(4) + ")"
                    ctx.stroke()
                }
            }
        }
    }

    // Blurred backdrop, cut to the rounded shape
    Item {
        visible: root.backdrop !== null
        x: -root.bleed
        y: -root.bleed
        width: root.width + 2 * root.bleed
        height: root.height + 2 * root.bleed

        ShaderEffectSource {
            id: grab
            anchors.fill: parent
            sourceItem: root.backdrop
            live: false
            visible: false
        }
        Item {
            id: mask
            anchors.fill: parent
            layer.enabled: true
            visible: false
            Rectangle {
                x: root.bleed
                y: root.bleed
                width: root.width
                height: root.height
                radius: root.effectiveRadius
                color: "black"
            }
        }
        MultiEffect {
            anchors.fill: parent
            source: grab
            autoPaddingEnabled: false
            blurEnabled: true
            blur: root.blurAmount
            blurMax: 48
            saturation: 0.12
            maskEnabled: true
            maskSource: mask
            maskThresholdMin: 0.5
            maskSpreadAtMin: 1.0
        }
    }

    // Tint, light and rim
    Canvas {
        id: face
        anchors.fill: parent
        onPaint: {
            const ctx = getContext("2d")
            ctx.reset()
            const w = root.width, h = root.height, r = root.effectiveRadius
            if (w <= 0 || h <= 0)
                return

            ctx.save()
            root.path(ctx, 0, 0, w, h, r)
            ctx.clip()

            const c = root.glassTint
            ctx.fillStyle = Qt.rgba(c.r, c.g, c.b, root.glassOpacity)
            ctx.fillRect(0, 0, w, h)

            // Soft light falling from the top
            const top = ctx.createLinearGradient(0, 0, 0, h)
            top.addColorStop(0.0, root.white(0.13 * root.upperReflection))
            top.addColorStop(0.5, root.white(0.035 * root.upperReflection))
            top.addColorStop(1.0, root.white(0.012 * root.lowerReflection))
            ctx.fillStyle = top
            ctx.fillRect(0, 0, w, h)

            // One broad diagonal sheen on the left
            const sheen = ctx.createLinearGradient(0, 0, w * 0.45, h * 1.6)
            sheen.addColorStop(0.0, root.white(0.075 * root.sideReflection))
            sheen.addColorStop(0.6, root.white(0))
            ctx.fillStyle = sheen
            ctx.fillRect(0, 0, w, h)
            ctx.restore()

            // Hairline rim, brightest at top-left and bottom-right
            const k = root.rimOpacity, o = root.rimWidth / 2
            const rim = ctx.createLinearGradient(0, 0, w, h)
            rim.addColorStop(0.00, root.white(k * 1.25))
            rim.addColorStop(0.22, root.white(k * 0.55))
            rim.addColorStop(0.55, root.white(k * 0.30))
            rim.addColorStop(0.82, root.white(k * 0.45))
            rim.addColorStop(1.00, root.white(k * 1.0))
            root.path(ctx, o, o, w - 2 * o, h - 2 * o, r - o)
            ctx.lineWidth = root.rimWidth
            ctx.strokeStyle = rim
            ctx.stroke()

            // Thin inner highlight that gives the edge its thickness
            const inner = ctx.createLinearGradient(0, 0, 0, h)
            inner.addColorStop(0.0, root.white(0.11 * root.bodyDepth))
            inner.addColorStop(0.3, root.white(0))
            inner.addColorStop(1.0, root.white(0.04 * root.bodyDepth))
            root.path(ctx, 1.5, 1.5, w - 3, h - 3, r - 1.5)
            ctx.lineWidth = 1
            ctx.strokeStyle = inner
            ctx.stroke()
        }
    }
}
