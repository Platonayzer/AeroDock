/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-2.0-or-later
*/

import QtQuick
import QtQuick.Layouts

import org.kde.kirigami as Kirigami
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents3

import org.kde.taskmanager as TaskManager

PlasmoidItem {
    id: root

    // ---- Plasmoid foundation -------------------------------------------------
    // No fullRepresentation/compactRepresentation is assigned on purpose:
    // following the upstream taskmanager applet, the children of the
    // PlasmoidItem root are shown directly in the panel (verified in
    // AppletQuickItem::init(): without fullRepresentation the root children
    // are the only representation). This avoids the popup machinery.

    toolTipMainText: i18n("AeroDock")
    toolTipSubText: i18n("Application dock")

    // Content-based width; the panel decides the height.
    Layout.fillWidth: false
    Layout.fillHeight: true
    Layout.minimumWidth: dockRow.implicitWidth + 2 * dockPadding
    Layout.preferredWidth: dockRow.implicitWidth + 2 * dockPadding
    Layout.maximumWidth: Infinity
    Layout.minimumHeight: Kirigami.Units.iconSizes.medium

    readonly property int dockPadding: Math.round(Kirigami.Units.smallSpacing / 2) + 2

    // Icon size actually used: schema bounds it to [16,128]; inside a panel
    // the available height is the hard limit, so icons never overflow.
    readonly property int effectiveIconSize: Math.max(16,
        Math.min(Plasmoid.configuration.iconSize, height - 2 * dockPadding))

    // ---- The dock model (single source of truth, ADR-002) --------------------
    TaskManager.TasksModel {
        id: tasksModel

        // Pinning: the launcher list is persisted in the widget configuration
        // (ADR-006). Two-way sync, same pattern as the upstream taskmanager.
        onLauncherListChanged: {
            Plasmoid.configuration.pinnedLaunchers = launcherList;
        }
        Component.onCompleted: {
            if (Plasmoid.configuration.pinnedLaunchers) {
                launcherList = Plasmoid.configuration.pinnedLaunchers;
            }
        }

        // Dock-style task merging (verified semantics in taskfilterproxymodel.
        // cpp acceptsRow()): with hideActivatedLaunchers the launcher row of a
        // running app is hidden and the app's window task takes its place,
        // so a pinned app always occupies exactly one position.
        sortMode: TaskManager.TasksModel.SortManual
        separateLaunchers: true
        hideActivatedLaunchers: true

        // P1 shows the union of pinned launchers and running apps without
        // desktop/screen/activity filtering (that is stage P3).
        filterByCurrentVirtualDesktop: false
        filterByScreen: false
        filterByActivity: false

        // Grouping UI arrives in P2; with grouping disabled every window is
        // its own row (documented limitation of P1).
        groupMode: TaskManager.TasksModel.GroupDisabled
    }

    // ---- Visual root ----------------------------------------------------------
    DockBackground {
        id: dockBackground

        anchors.fill: parent

        RowLayout {
            id: dockRow

            anchors.centerIn: parent
            spacing: Math.max(0, Plasmoid.configuration.iconSpacing)

            Repeater {
                id: iconRepeater

                model: tasksModel

                delegate: DockIcon {
                    id: dockIcon

                    required property var model
                    required property int index

                    readonly property var taskModelIndex: tasksModel.makeModelIndex(index)

                    Layout.preferredWidth: root.effectiveIconSize
                    Layout.preferredHeight: root.effectiveIconSize

                    iconSource: model.decoration
                    labelText: model.display
                    appName: model.AppName || model.display
                    isLauncher: model.IsLauncher
                    isWindow: model.IsWindow
                    isStartup: model.IsStartup

                    onClicked: tasksModel.requestActivate(taskModelIndex)
                    onMiddleClicked: tasksModel.requestNewInstance(taskModelIndex)
                    onContextMenuRequested: root.openContextMenu(dockIcon, taskModelIndex, index)
                }
            }

            // Empty state: a discoverable hint instead of a zero-width dock.
            PlasmaComponents3.Label {
                visible: tasksModel.count === 0
                Layout.maximumWidth: Kirigami.Units.gridUnit * 12
                wrapMode: Text.Wrap
                horizontalAlignment: Text.AlignHCenter
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.textColor
                text: i18n("AeroDock is empty. Launch an app and right-click its icon to pin it.")
            }
        }
    }

    // ---- Context menu (pin/unpin, launch, reorder, configure) -----------------
    // The menu is created on demand and destroys itself when closed (the
    // same lifecycle as the upstream taskmanager ContextMenu.qml).
    Component {
        id: contextMenuComponent

        DockContextMenu {}
    }

    function openContextMenu(iconItem, modelIndex, taskIndex) {
        contextMenuComponent.createObject(iconItem, {
            "visualParent": iconItem,
            "modelIndex": modelIndex,
            "taskIndex": taskIndex,
            "tasksModel": tasksModel,
        }).openRelative();
    }

    // ---- Pinning helpers (verified TasksModel API) ----------------------------
    function movePinned(fromRow, toRow) {
        tasksModel.move(fromRow, toRow);
        tasksModel.syncLaunchers();
    }

    // Keep the persisted list authoritative across config edits made outside
    // the model. setLauncherList() ignores equal values, so this cannot loop
    // (same pattern as the upstream taskmanager applet).
    Connections {
        target: Plasmoid.configuration

        function onPinnedLaunchersChanged(): void {
            tasksModel.launcherList = Plasmoid.configuration.pinnedLaunchers;
        }
    }
}
