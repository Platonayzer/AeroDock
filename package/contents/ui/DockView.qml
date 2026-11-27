/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-2.0-or-later
*/

import QtQuick
import QtQuick.Layouts

import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents3

// Primary visual Dock interface, extracted from main.qml in P1.1 (TD-010).
//
// The component renders everything the user sees and handles the direct
// icon interactions: background, icon row, empty-state hint and the
// per-icon context menu. It is deliberately independent of the applet
// root: no Plasmoid, no Plasma containment, no widget configuration is
// accessed here. The host supplies the tasks model, the appearance
// values and the panel edge, and receives the "configure" request as a
// signal. This is the component a custom Plasma Panel containment will
// host in P2; the current Plasmoid (main.qml) is just its first host.
Item {
    id: root

    // ---- Inputs: data and behavior -------------------------------------------
    // The single source of truth for pinned and running applications
    // (ADR-002). Any QAbstractItemModel exposing the TasksModel roles
    // works; the host owns its creation, filters and persistence sync.
    required property var tasksModel

    // Edge the dock sits on (PlasmaCore.Types.*Edge). Drives tooltip and
    // context-menu placement. Default matches the expected bottom dock.
    property int edgeLocation: PlasmaCore.Types.BottomEdge

    // ---- Inputs: appearance (defaults mirror the KConfig XT schema) ---------
    property int iconSize: 48
    property int iconSpacing: 8
    property int backgroundOpacity: 75
    property int cornerRadius: 12
    property string themeMode: "auto"
    property color backgroundColor: "#2a2a35"

    // ---- Output ---------------------------------------------------------------
    // The context menu's "Configure AeroDock…" entry is surfaced to the
    // host: the host knows how configuration is opened in its context
    // (the applet opens the widget dialog; a panel containment will
    // decide its own).
    signal configureRequested()

    // ---- Sizing ---------------------------------------------------------------
    // Space around the icon row; the height available in the host is the
    // hard limit for the icon size, so icons never overflow the dock.
    readonly property int dockPadding: Math.round(Kirigami.Units.smallSpacing / 2) + 2

    // Implicit footprint: lets the host size itself from the content
    // (Layout.preferredWidth binds to this in the applet host).
    implicitWidth: dockRow.implicitWidth + 2 * dockPadding
    implicitHeight: dockRow.implicitHeight + 2 * dockPadding

    // Icon size actually used: bounded by the host height minus padding
    // (schema bounds the configured value itself to [16,128]).
    readonly property int effectiveIconSize: Math.max(16,
        Math.min(root.iconSize, Math.floor(root.height) - 2 * dockPadding))

    // ---- Visual root ----------------------------------------------------------
    DockBackground {
        anchors.fill: parent

        backgroundOpacity: root.backgroundOpacity
        cornerRadius: root.cornerRadius
        themeMode: root.themeMode
        backgroundColor: root.backgroundColor
    }

    RowLayout {
        id: dockRow

        anchors.centerIn: parent
        spacing: Math.max(0, root.iconSpacing)

        Repeater {
            model: root.tasksModel

            delegate: DockIcon {
                id: dockIcon

                required property var model
                required property int index

                readonly property var taskModelIndex: root.tasksModel.makeModelIndex(index)

                Layout.preferredWidth: root.effectiveIconSize
                Layout.preferredHeight: root.effectiveIconSize

                edgeLocation: root.edgeLocation

                iconSource: model.decoration
                labelText: model.display
                appName: model.AppName || model.display
                isLauncher: model.IsLauncher
                isWindow: model.IsWindow
                isStartup: model.IsStartup

                onClicked: root.tasksModel.requestActivate(taskModelIndex)
                onMiddleClicked: root.tasksModel.requestNewInstance(taskModelIndex)
                onContextMenuRequested: root.openContextMenu(dockIcon, taskModelIndex, index)
            }
        }

        // Empty state: a discoverable hint instead of a zero-width dock.
        PlasmaComponents3.Label {
            visible: root.tasksModel.count === 0
            Layout.maximumWidth: Kirigami.Units.gridUnit * 12
            wrapMode: Text.Wrap
            horizontalAlignment: Text.AlignHCenter
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.textColor
            text: i18n("AeroDock is empty. Launch an app and right-click its icon to pin it.")
        }
    }

    // ---- Context menu (pin/unpin, launch, reorder, configure) -----------------
    // The menu is created on demand and destroys itself when closed (the
    // same lifecycle as the upstream taskmanager ContextMenu.qml).
    Component {
        id: contextMenuComponent

        DockContextMenu {
            onConfigureRequested: root.configureRequested()
        }
    }

    function openContextMenu(iconItem, modelIndex, taskIndex) {
        contextMenuComponent.createObject(iconItem, {
            "visualParent": iconItem,
            "modelIndex": modelIndex,
            "taskIndex": taskIndex,
            "tasksModel": root.tasksModel,
            "edgeLocation": root.edgeLocation,
        }).openRelative();
    }
}
