/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-2.0-or-later
*/

import QtQuick
import QtQuick.Layouts

import org.kde.kirigami as Kirigami
import org.kde.plasma.plasmoid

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
    Layout.minimumWidth: dockView.implicitWidth
    Layout.preferredWidth: dockView.implicitWidth
    Layout.maximumWidth: Infinity
    Layout.minimumHeight: Kirigami.Units.iconSizes.medium

    // ---- The dock model (single source of truth, ADR-002) --------------------
    // Infrastructure stays in the host: model creation and configuration,
    // pinning persistence, panel placement. Everything the user sees lives
    // in DockView (TD-010).
    TaskManager.TasksModel {
        id: dockTasksModel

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

    // ---- The dock visual (extracted in P1.1) ----------------------------------
    DockView {
        id: dockView

        anchors.fill: parent

        tasksModel: dockTasksModel
        edgeLocation: Plasmoid.location

        iconSize: Plasmoid.configuration.iconSize
        iconSpacing: Plasmoid.configuration.iconSpacing
        backgroundOpacity: Plasmoid.configuration.backgroundOpacity
        cornerRadius: Plasmoid.configuration.cornerRadius
        themeMode: Plasmoid.configuration.themeMode
        backgroundColor: Plasmoid.configuration.backgroundColor

        // The Plasmoid host opens the widget's own configuration dialog;
        // a future panel containment host will decide its own way (P2).
        onConfigureRequested: root.openConfigureDialog()
    }

    function openConfigureDialog() {
        const action = Plasmoid.internalAction("configure");
        if (action) {
            action.trigger();
        }
    }

    // Keep the persisted list authoritative across config edits made outside
    // the model. setLauncherList() ignores equal values, so this cannot loop
    // (same pattern as the upstream taskmanager applet).
    Connections {
        target: Plasmoid.configuration

        function onPinnedLaunchersChanged(): void {
            dockTasksModel.launcherList = Plasmoid.configuration.pinnedLaunchers;
        }
    }
}
