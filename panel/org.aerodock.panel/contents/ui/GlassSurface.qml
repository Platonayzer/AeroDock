/*
    SPDX-License-Identifier: GPL-3.0-or-later

    AeroDock Liquid Glass Surface — standalone reusable QML component.

    Visual target: the supplied dark liquid-glass capsule reference.
    Pure QtQuick; no Plasma-specific imports, shaders, timers, effects,
    image assets, network access, or input handlers.

    The host owns geometry and stacking. Give this component the same
    width/height as the dock background and place it behind dock content.
*/

import QtQuick

Item {
    id: root

    // Useful defaults for a compact horizontal dock. The host may set
    // width/height explicitly; the component never changes host geometry.
    implicitWidth: 320
    implicitHeight: 76

    // ---- Public tuning API ------------------------------------------------
    property color glassTint: "#272a30"
    property real glassOpacity: 0.84
    property real radius: 24

    // One quiet perimeter contour. Set to 0 for a completely rimless look.
    property real rimOpacity: 0.19
    property real rimWidth: 1.0

    // Soft external contact shadow. These are broad, low-alpha bands,
    // not multiple outlines. Set shadowOpacity to 0 to disable them.
    property real shadowOpacity: 1.0
    property real shadowAlpha1: 0.035
    property real shadowAlpha2: 0.025
    property real shadowAlpha3: 0.015
    property int shadowSpread1: 2
    property int shadowSpread2: 6
    property int shadowSpread3: 12

    // Optional subtle top-to-body material depth. This is deliberately
    // low contrast; it must never read as a separate horizontal stripe.
    property real depthOpacity: 0.035

    readonly property real effectiveRadius:
        Math.max(0, Math.min(radius, Math.min(width, height) / 2))

    // ---- Shadow halo: three broad, low-contrast rings ---------------------
    Rectangle {
        anchors.centerIn: parent
        width: root.width + 2 * root.shadowSpread3
        height: root.height + 2 * root.shadowSpread3
        radius: root.effectiveRadius + root.shadowSpread3
        color: "transparent"
        border.width: root.shadowSpread3
        border.color: Qt.rgba(0, 0, 0, root.shadowAlpha3 * root.shadowOpacity)
    }

    Rectangle {
        anchors.centerIn: parent
        width: root.width + 2 * root.shadowSpread2
        height: root.height + 2 * root.shadowSpread2
        radius: root.effectiveRadius + root.shadowSpread2
        color: "transparent"
        border.width: root.shadowSpread2
        border.color: Qt.rgba(0, 0, 0, root.shadowAlpha2 * root.shadowOpacity)
    }

    Rectangle {
        anchors.centerIn: parent
        width: root.width + 2 * root.shadowSpread1
        height: root.height + 2 * root.shadowSpread1
        radius: root.effectiveRadius + root.shadowSpread1
        color: "transparent"
        border.width: root.shadowSpread1
        border.color: Qt.rgba(0, 0, 0, root.shadowAlpha1 * root.shadowOpacity)
    }

    // ---- Single translucent glass body -----------------------------------
    Rectangle {
        id: glassBody
        anchors.fill: parent
        radius: root.effectiveRadius

        color: Qt.rgba(root.glassTint.r,
                       root.glassTint.g,
                       root.glassTint.b,
                       root.glassOpacity)

        // Exactly one perimeter stroke. No nested outline, inset glow,
        // floating top stripe, or decorative frame.
        border.width: root.rimWidth
        border.color: Qt.rgba(1, 1, 1, root.rimOpacity)
    }

}
