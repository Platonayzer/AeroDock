/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-2.0-or-later
*/

import QtQuick

import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.extras as PlasmaExtras

import org.kde.taskmanager as TaskManager

PlasmaExtras.Menu {
    id: menu

    required property var tasksModel
    required property var modelIndex
    property int taskIndex: -1
    // Edge the host dock is on (PlasmaCore.Types.*Edge); supplied by the
    // host since P1.1 so the menu does not touch Plasmoid (TD-010).
    property int edgeLocation: PlasmaCore.Types.BottomEdge
    // Emitted instead of reaching into the applet root: the host decides
    // how to open a settings dialog (TD-010).
    signal configureRequested()

    readonly property var atm: TaskManager.AbstractTasksModel

    function get(role): var {
        return tasksModel.data(modelIndex, role);
    }

    placement: {
        if (menu.edgeLocation === PlasmaCore.Types.LeftEdge) {
            return PlasmaExtras.Menu.RightPosedTopAlignedPopup;
        } else if (menu.edgeLocation === PlasmaCore.Types.TopEdge) {
            return PlasmaExtras.Menu.BottomPosedLeftAlignedPopup;
        } else if (menu.edgeLocation === PlasmaCore.Types.RightEdge) {
            return PlasmaExtras.Menu.LeftPosedTopAlignedPopup;
        } else {
            return PlasmaExtras.Menu.TopPosedLeftAlignedPopup;
        }
    }

    // Destroy on close. PlasmaExtras.Menu has no "closed" signal (verified
    // against libplasma qmenu.h: the lifecycle signal is statusChanged with
    // the Status enum). This is the upstream task manager's pattern
    // (plasma-desktop applets/taskmanager/qml/ContextMenu.qml).
    onStatusChanged: {
        if (status === PlasmaExtras.Menu.Closed) {
            menu.destroy();
        }
    }

    PlasmaExtras.MenuItem {
        text: i18nc("menu action", "&New Window")
        icon: "window-new"
        visible: menu.get(menu.atm.CanLaunchNewInstance) === true
        onClicked: tasksModel.requestNewInstance(menu.modelIndex)
    }

    PlasmaExtras.MenuItem {
        text: i18nc("menu action", "&Pin to AeroDock")
        icon: "window-pin"
        // Offer pinning on window rows that do not have a launcher yet.
        visible: menu.get(menu.atm.IsLauncher) !== true
            && menu.get(menu.atm.LauncherUrl).toString() !== ""
        onClicked: tasksModel.requestAddLauncher(menu.get(menu.atm.LauncherUrl))
    }

    PlasmaExtras.MenuItem {
        text: i18nc("menu action", "Un&pin from AeroDock")
        icon: "window-unpin"
        visible: menu.get(menu.atm.IsLauncher) === true
        onClicked: tasksModel.requestRemoveLauncher(menu.get(menu.atm.LauncherUrlWithoutIcon))
    }

    PlasmaExtras.MenuItem {
        separator: true
        visible: menu.taskIndex > 0
    }

    PlasmaExtras.MenuItem {
        text: i18nc("menu action", "Move &left")
        icon: "arrow-left"
        visible: menu.taskIndex > 0
        onClicked: {
            menu.tasksModel.move(menu.taskIndex, menu.taskIndex - 1);
            menu.tasksModel.syncLaunchers();
        }
    }

    PlasmaExtras.MenuItem {
        text: i18nc("menu action", "Move &right")
        icon: "arrow-right"
        // Moving is only offered between launcher rows (the pinned section).
        visible: menu.taskIndex >= 0 && menu.taskIndex < menu.tasksModel.launcherCount - 1
        onClicked: {
            menu.tasksModel.move(menu.taskIndex, menu.taskIndex + 1);
            menu.tasksModel.syncLaunchers();
        }
    }

    PlasmaExtras.MenuItem {
        separator: true
    }

    PlasmaExtras.MenuItem {
        text: i18nc("menu action", "&Configure AeroDock…")
        icon: "preferences-system"
        onClicked: menu.configureRequested()
    }
}
