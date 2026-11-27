/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-2.0-or-later
*/

import QtQuick

import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents3

PlasmaCore.ToolTipArea {
    id: icon

    // ---- Inputs from the delegate site (DockView) -----------------------------
    property var iconSource: ""
    property string labelText: ""
    property string appName: ""
    property bool isLauncher: false
    property bool isWindow: false
    property bool isStartup: false
    // Edge the host dock is on (PlasmaCore.Types.*Edge); supplied by the
    // host since P1.1 so the delegate does not touch Plasmoid (TD-010).
    property int edgeLocation: PlasmaCore.Types.BottomEdge

    signal clicked()
    signal middleClicked()
    signal contextMenuRequested()

    // Basic tooltip showing the application name (P1 scope: text tooltips;
    // window previews belong to a later stage).
    mainText: appName || labelText
    subText: isLauncher ? i18n("Click to launch") : labelText
    location: icon.edgeLocation

    Accessible.name: appName || labelText
    Accessible.role: Accessible.Button
    Accessible.description: isLauncher
        ? i18n("Launch %1", appName || labelText)
        : i18n("Activate %1", appName || labelText)

    // ---- Hover feedback (event-driven, no timers) -----------------------------
    Rectangle {
        id: hoverHighlight

        anchors.fill: parent
        radius: Math.min(width, height) / 4
        color: Kirigami.Theme.highlightColor
        opacity: icon.containsMouse && !icon.isStartup ? 0.25 : 0

        // Short, event-triggered fade; no looping animation.
        Behavior on opacity {
            NumberAnimation {
                duration: Kirigami.Units.shortDuration
                easing.type: Easing.OutCubic
            }
        }
    }

    Kirigami.Icon {
        anchors.centerIn: parent
        width: Math.min(parent.width, parent.height)
        height: width
        source: icon.iconSource
        active: icon.containsMouse
    }

    // Running indicator: a small dot under running apps (launcher rows never
    // show it; a pinned app that is running appears as a window task row).
    Rectangle {
        visible: (icon.isWindow || icon.isStartup) && !icon.isLauncher
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        width: Math.max(3, Math.round(parent.width / 10))
        height: width
        radius: width / 2
        color: Kirigami.Theme.highlightColor
    }

    // Startup feedback while the app is being launched.
    Loader {
        anchors.centerIn: parent
        width: Math.min(parent.width, parent.height) * 0.6
        height: width
        active: icon.isStartup
        sourceComponent: PlasmaComponents3.BusyIndicator {
            anchors.fill: parent
        }
    }

    // ---- Interaction -----------------------------------------------------------
    TapHandler {
        acceptedButtons: Qt.LeftButton
        onTapped: icon.clicked()
    }

    TapHandler {
        acceptedButtons: Qt.RightButton
        onTapped: icon.contextMenuRequested()
    }

    TapHandler {
        acceptedButtons: Qt.MiddleButton
        onTapped: icon.middleClicked()
    }
}
