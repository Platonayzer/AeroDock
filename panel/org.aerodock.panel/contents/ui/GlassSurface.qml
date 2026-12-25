/*
    SPDX-License-Identifier: GPL-3.0-or-later

    AeroDock Liquid Glass Surface — glossy / viscous material edition.

    Qt 6 / QtQuick only. The host owns geometry and stacking.
    This component simulates a dark glass material with layered gradients,
    broad curved reflections, a restrained luminous rim and a soft halo.

    IMPORTANT:
    - This is a material treatment, not true compositor blur/refraction.
    - The existing AeroDock NoBackground panel contract disables
      blur-behind for this PanelView on the supported Plasma path.
    - No timers, animations, shaders, images, C++, input handlers or
      additional processes are used.
*/

import QtQuick

Item {
    id: root

    implicitWidth: 320
    implicitHeight: 76

    // Public tuning API
    property color glassTint: "#171b22"
    property real glassOpacity: 0.94
    property real radius: 25

    // The rim is one continuous contour, with restrained brightness.
    property real rimOpacity: 0.34
    property real rimWidth: 1.0

    // Material depth and specular reflections.
    property real bodyDepth: 1.0
    property real upperReflection: 1.0
    property real lowerReflection: 0.55
    property real sideReflection: 0.75

    // Soft external shadow halo.
    property real shadowOpacity: 1.0
    property real shadowAlpha1: 0.075
    property real shadowAlpha2: 0.045
    property real shadowAlpha3: 0.022
    property int shadowSpread1: 2
    property int shadowSpread2: 6
    property int shadowSpread3: 12

    readonly property real effectiveRadius:
        Math.max(0, Math.min(radius, Math.min(width, height) / 2))

    // One broad, soft external halo. These low-alpha bands should merge
    // visually into a shadow, never read as three separate outlines.
    Rectangle {
        anchors.centerIn: parent
        width: root.width + 2 * root.shadowSpread3
        height: root.height + 2 * root.shadowSpread3
        radius: root.effectiveRadius + root.shadowSpread3
        color: "transparent"
        border.width: root.shadowSpread3
        border.color: Qt.rgba(0.0, 0.0, 0.0,
                              root.shadowAlpha3 * root.shadowOpacity)
    }

    Rectangle {
        anchors.centerIn: parent
        width: root.width + 2 * root.shadowSpread2
        height: root.height + 2 * root.shadowSpread2
        radius: root.effectiveRadius + root.shadowSpread2
        color: "transparent"
        border.width: root.shadowSpread2
        border.color: Qt.rgba(0.0, 0.0, 0.0,
                              root.shadowAlpha2 * root.shadowOpacity)
    }

    Rectangle {
        anchors.centerIn: parent
        width: root.width + 2 * root.shadowSpread1
        height: root.height + 2 * root.shadowSpread1
        radius: root.effectiveRadius + root.shadowSpread1
        color: "transparent"
        border.width: root.shadowSpread1
        border.color: Qt.rgba(0.0, 0.0, 0.0,
                              root.shadowAlpha1 * root.shadowOpacity)
    }

    // Main glass volume: a dark, multi-stop body instead of a flat grey fill.
    Rectangle {
        id: glassBody
        anchors.fill: parent
        radius: root.effectiveRadius
        opacity: root.bodyDepth

        gradient: Gradient {
            orientation: Gradient.Vertical
            GradientStop { position: 0.00; color: Qt.rgba(0.34, 0.38, 0.45, root.glassOpacity * 0.48) }
            GradientStop { position: 0.08; color: Qt.rgba(0.17, 0.20, 0.26, root.glassOpacity * 0.92) }
            GradientStop { position: 0.34; color: Qt.rgba(0.105, 0.125, 0.165, root.glassOpacity) }
            GradientStop { position: 0.68; color: Qt.rgba(0.075, 0.090, 0.125, root.glassOpacity) }
            GradientStop { position: 0.92; color: Qt.rgba(0.13, 0.15, 0.19, root.glassOpacity * 0.96) }
            GradientStop { position: 1.00; color: Qt.rgba(0.30, 0.33, 0.39, root.glassOpacity * 0.52) }
        }
    }

    // Broad upper-left reflection. Its elliptical fade creates a soft,
    // curved reflection rather than a straight horizontal highlight line.
    Rectangle {
        width: root.width * 0.78
        height: root.height * 0.82
        x: -root.width * 0.13
        y: -root.height * 0.30
        radius: height / 2
        rotation: 17
        opacity: root.upperReflection
        gradient: Gradient {
            orientation: Gradient.Vertical
            GradientStop { position: 0.00; color: Qt.rgba(0.92, 0.96, 1.0, 0.18) }
            GradientStop { position: 0.28; color: Qt.rgba(0.74, 0.81, 0.92, 0.105) }
            GradientStop { position: 0.70; color: Qt.rgba(0.55, 0.64, 0.78, 0.035) }
            GradientStop { position: 1.00; color: Qt.rgba(0.45, 0.55, 0.70, 0.0) }
        }
    }

    // A wide, dim central reflection adds a sense of curved volume.
    Rectangle {
        width: root.width * 0.92
        height: root.height * 0.48
        x: root.width * 0.08
        y: root.height * 0.24
        radius: height / 2
        rotation: -7
        opacity: root.sideReflection
        gradient: Gradient {
            orientation: Gradient.Vertical
            GradientStop { position: 0.00; color: Qt.rgba(0.72, 0.79, 0.90, 0.0) }
            GradientStop { position: 0.40; color: Qt.rgba(0.70, 0.78, 0.91, 0.045) }
            GradientStop { position: 0.68; color: Qt.rgba(0.82, 0.88, 0.98, 0.065) }
            GradientStop { position: 1.00; color: Qt.rgba(0.72, 0.80, 0.92, 0.0) }
        }
    }

    // Lower curved bounce light. Kept subtle so the glass stays dark.
    Rectangle {
        width: root.width * 0.70
        height: root.height * 0.42
        x: root.width * 0.25
        y: root.height * 0.66
        radius: height / 2
        opacity: root.lowerReflection
        gradient: Gradient {
            orientation: Gradient.Vertical
            GradientStop { position: 0.00; color: Qt.rgba(0.68, 0.75, 0.88, 0.0) }
            GradientStop { position: 0.58; color: Qt.rgba(0.74, 0.81, 0.93, 0.035) }
            GradientStop { position: 1.00; color: Qt.rgba(0.90, 0.94, 1.0, 0.13) }
        }
    }

    // The single continuous edge contour. The gradient varies its
    // luminosity around the capsule; it is not a second inset frame.
    Rectangle {
        anchors.fill: parent
        radius: root.effectiveRadius
        color: "transparent"
        border.width: root.rimWidth
        border.color: Qt.rgba(0.82, 0.88, 0.98, root.rimOpacity)
    }

    // Restrained specular glint at the lower edge, integrated into the rim.
    // It is short, soft and inset; never a full-width top stripe.
    Rectangle {
        width: root.width * 0.42
        height: Math.max(1, root.rimWidth)
        x: root.width * 0.29
        y: root.height - root.rimWidth - 1
        radius: height / 2
        opacity: 0.42
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.0) }
            GradientStop { position: 0.5; color: Qt.rgba(0.92, 0.96, 1.0, 0.32) }
            GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0.0) }
        }
    }
}
