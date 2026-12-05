/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later

    AeroDock — TaskContextMenu: the S3.4 right-click context menu of one
    dock item (pin / unpin / reorder the pinned launchers).

    Ported from the launcher-management subset of the upstream plasma
    task manager's right-click menu (plasma-desktop
    applets/taskmanager/qml/ContextMenu.qml — verified against the
    Plasma 6.8 series, the project target): the same PlasmaExtras.Menu
    root, the same lazy per-click lifecycle (created by the host from a
    Component through createObject(), destroying itself when its status
    becomes Closed — PlasmaExtras.Menu has no "closed" signal; the
    lifecycle signal is statusChanged with the Status enum, the lesson
    of the first on-target P1 run), the same launcher URLs for the same
    operations, and the same native TasksModel methods. The menu file
    name follows the panel package's Task* namespace (TaskIcon,
    TaskTools, TaskContextMenu); the stage plan's provisional name
    "DockContextMenu.qml" was the P1 applet component this is adapted
    from (the S3.2 renaming precedent — documented in
    S3.4_REPORT.md § F).

    Menu contents (exactly the S3.4 scope — nothing of S3.5):

      an application that is NOT pinned   → "Pin to Dock"
      an application that IS pinned        → "Remove from Dock"
                                           + "Move earlier" (not first)
                                           + "Move later"   (not last)

    Identity, not rows (the S3.3 index rule, S3.4 form): the host
    captures this item's launcher URLs from the delegate's LIVE model
    data at menu-open time and passes them in as plain values. A
    launcher URL is a stable APPLICATION identity — unlike a row or a
    QModelIndex, which the model invalidates whenever it re-sorts and
    re-groups — so the menu stores URLs and nothing else. Every row-
    dependent decision is re-resolved at ACTION time inside
    movePinnedBy() below; pinning and unpinning need no row at all
    (they identify the launcher by URL in the model itself).

    Launcher identification never goes through names or icon names:
    pinned-ness is decided by TasksModel::launcherPosition() — the
    model's own matcher, which compares URLs the same way
    requestAddLauncher()/requestRemoveLauncher() do (query items
    ignored; tasksmodel.h:756, launchertasksmodel.cpp:527-537).

    URL semantics (both verified at source level — the reason for the
    distinction the brief asks about; launchertasksmodel.cpp:324-339):

      - ADD uses the row's `LauncherUrl` (tasksmodel.h:694): the
        resolved URL INCLUDING the iconData query item. The icon data
        is deliberately preserved when pinning, so a launcher created
        from a window the model could not map to a .desktop file
        still renders a correct icon (the icon travels inside the
        URL). Adding an already-pinned application is a safe no-op:
        equal URLs (query-insensitive) are merged, never duplicated
        (launchertasksmodel.cpp:168-180, "Merge duplicates").
      - REMOVE uses the row's `LauncherUrlWithoutIcon`
        (tasksmodel.h:707): the same URL minus the iconData query —
        removal only needs to IDENTIFY the launcher, and the
        without-icon role is the speed-optimization read (no fallback
        icon encoding; abstracttasksmodel.h:43-44). Unpinning never
        touches windows: requestRemoveLauncher() only removes the
        launcher from the launcher model and re-sorts (tasksmodel.cpp:
        1416-1432) — the application keeps running.

    The menu never touches Plasmoid (the TD-010 leaf boundary, like
    the P1 menu): the dock's edge is passed in by the host, and the
    menu instantiates no model, no timers, nothing animated — its only
    collaborator is the single TasksModel it is handed.
*/

import QtQuick

import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.extras as PlasmaExtras

import org.kde.taskmanager as TaskManager

PlasmaExtras.Menu {
    id: menu

    // ---- Inputs from the host delegate (main.qml) ------------------------
    // The single TasksModel, passed in (the menu adds no model of its own).
    required property var tasksModel
    // The right-clicked row's launcher URLs, captured by the host from the
    // delegate's live model data at menu-open time (see the header: URLs
    // are identity; rows are not).
    required property var launcherUrl            // pin target (WITH the icon query)
    required property var launcherUrlWithoutIcon // identity (remove / reorder)
    // Edge the dock is on (PlasmaCore.Types.*Edge) — supplied by the host,
    // which owns Plasmoid, so this component never does (TD-010).
    required property int edgeLocation

    // Role enum values for the data() invocable (the same namespace import
    // the S3.3 dispatcher uses — the enum keys are the role numbers).
    readonly property var atm: TaskManager.AbstractTasksModel

    // ---- Launcher identity (decided by the model, at menu-open time) -----
    // pinned / launcherPos are one-shot reads for item VISIBILITY (the menu
    // is a snapshot of the state at open; the plasma menu pattern). They
    // never feed the reorder itself — movePinnedBy() re-resolves
    // everything at action time.
    readonly property bool pinned: tasksModel.launcherPosition(launcherUrlWithoutIcon) !== -1
    readonly property int launcherPos: tasksModel.launcherPosition(launcherUrlWithoutIcon)
    // The size of the pinned section: launcherList carries exactly one
    // serialized entry per pinned launcher — running or not (launchInPlace
    // keeps every pinned slot occupied by the launcher row or by its app's
    // window/group row; launchertasksmodel.cpp:378-400).
    readonly property int pinnedCount: tasksModel.launcherList.length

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

    // Destroy on close (the on-target-proven P1 pattern, identical to
    // upstream ContextMenu.qml: there is no "closed" signal — the
    // lifecycle signal is statusChanged, and Closed is the final status;
    // libplasma qmenu.h, docs/01-research.md § 4.4). Nothing menu-related
    // stays instantiated between right-clicks.
    onStatusChanged: {
        if (status === PlasmaExtras.Menu.Closed) {
            menu.destroy();
        }
    }

    // ---- Pin (running application without a pinned launcher) -------------
    // Visible on any non-pinned item that offers a launcher URL — including
    // a grouped application (the group's roles pass through from its first
    // child, so this pins the application, which is what the icon means).
    // Never visible together with "Remove from Dock" (mutually exclusive
    // on the same `pinned` state).
    PlasmaExtras.MenuItem {
        text: i18n("Pin to Dock")
        icon: "window-pin"
        visible: !menu.pinned
        onClicked: menu.tasksModel.requestAddLauncher(menu.launcherUrl)
    }

    // ---- Unpin (pinned launcher, running or not) ---------------------------
    // requestRemoveLauncher() identifies the launcher by URL and removes it
    // from the launcher model only; the application's windows are untouched
    // and keep running (the brief's no-termination guarantee).
    PlasmaExtras.MenuItem {
        text: i18n("Remove from Dock")
        icon: "window-unpin"
        visible: menu.pinned
        onClicked: menu.tasksModel.requestRemoveLauncher(menu.launcherUrlWithoutIcon)
    }

    // ---- Reorder (pinned launcher that can move in that direction) ---------
    // "Move earlier" is hidden for the first pinned launcher, "Move later"
    // for the last (launcherPos is the launcher's position in the pinned
    // order — 0-based, so pos 0 has none before it and pos pinnedCount-1
    // none after it). Every gate also requires `pinned` itself: an
    // unpinned item reports launcherPos === -1, which would otherwise
    // satisfy the "later" comparison — an ordinary running window never
    // gets reordering actions.
    PlasmaExtras.MenuItem {
        separator: true
        visible: menu.pinned && (menu.launcherPos > 0
                                 || menu.launcherPos < menu.pinnedCount - 1)
    }

    PlasmaExtras.MenuItem {
        text: i18n("Move earlier")
        icon: "arrow-left"
        visible: menu.pinned && menu.launcherPos > 0
        onClicked: menu.movePinnedBy(-1)
    }

    PlasmaExtras.MenuItem {
        text: i18n("Move later")
        icon: "arrow-right"
        visible: menu.pinned && menu.launcherPos < menu.pinnedCount - 1
        onClicked: menu.movePinnedBy(1)
    }

    // ---- The reorder (rows re-resolved at ACTION time) ---------------------
    // The menu can be open for seconds while the model changes under it
    // (windows open and close, apps group and ungroup, launchers are added
    // or removed elsewhere), so NOTHING captured at open time is trusted
    // for row math. The brief's verified-safe procedure, adapted to the
    // actual API (every step re-reads the model; documented in
    // S3.4_REPORT.md § D):
    //
    //   1. re-read this application's launcher position NOW (unpinned
    //      while the menu was open → safe no-op);
    //   2. find the CURRENT top-level row occupying that launcher's slot —
    //      the launcher row itself, or (launchInPlace) the running
    //      window/group row standing in at the slot — by matching each
    //      row's LauncherUrlWithoutIcon through launcherPosition(), the
    //      model's own URL matcher (never string comparison, never a
    //      stored row);
    //   3. check the DESTINATION: it must be inside the model bounds and
    //      itself be a pinned launcher slot (its row URL must resolve to a
    //      launcher position) — the launcher section is contiguous and
    //      leading, so this confines the move to the pinned section and
    //      can never drag a running window into or out of it. The model
    //      then enforces the same barrier again server-side
    //      (tasksmodel.cpp:1650-1669: "Don't allow launchers to be moved
    //      past the last launcher" / "tasks to be moved into the
    //      launchers") — defense in depth;
    //   4. move() the row, then syncLaunchers() to commit the new order to
    //      launcherList (tasksmodel.h:960-981) — the existing S3.1 sync
    //      then persists it, exactly like every other launcherList change.
    function movePinnedBy(delta) {
        const pos = tasksModel.launcherPosition(launcherUrlWithoutIcon);
        if (pos === -1) {
            return; // unpinned while the menu was open — no stale-row action
        }

        let row = -1;
        for (let i = 0; i < tasksModel.count; ++i) {
            const rowUrl = tasksModel.data(tasksModel.makeModelIndex(i),
                                            atm.LauncherUrlWithoutIcon);
            if (tasksModel.launcherPosition(rowUrl) === pos) {
                row = i; // this pinned application's one visible slot row
                break;
            }
        }
        if (row === -1) {
            return; // its row vanished (defensive no-op; request methods
                    // would reject a stale index anyway)
        }

        const newPos = row + delta;
        if (newPos < 0 || newPos >= tasksModel.count) {
            return; // outside the model — cannot happen for a correct
                    // visibility snapshot, checked anyway
        }

        const neighborUrl = tasksModel.data(tasksModel.makeModelIndex(newPos),
                                            atm.LauncherUrlWithoutIcon);
        if (tasksModel.launcherPosition(neighborUrl) === -1) {
            return; // the destination is not a pinned launcher slot —
                    // never move an item out of the pinned section
        }

        tasksModel.move(row, newPos);
        tasksModel.syncLaunchers();
    }
}
