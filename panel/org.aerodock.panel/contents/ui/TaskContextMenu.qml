/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later

    AeroDock — TaskContextMenu: the right-click context menu of one
    dock item. Stage S3.4: launcher management (pin / unpin / reorder
    the pinned launchers). Stage S3.5: window management — a running
    window gets Activate Window / Close Window, a grouped application
    gets its individual windows listed (activate / close each) plus
    Close All Windows behind a confirmation submenu.

    Ported from the launcher-management subset of the upstream plasma
    task manager's right-click menu (plasma-desktop
    applets/taskmanager/qml/ContextMenu.qml — verified against the
    Plasma 6.8 series, the project target): the same PlasmaExtras.Menu
    root, the same lazy per-click lifecycle (created by the host from a
    Component through createObject(), destroying itself when its status
    becomes Closed — PlasmaExtras.Menu has no "closed" signal; the
    lifecycle signal is statusChanged with the Status enum, the lesson
    of the first on-target P1 run), the same launcher URLs for the same
    operations, and the same native TasksModel methods. The upstream
    dynamic-menu mechanics are used for the window list (see below). The
    menu file name follows the panel package's Task* namespace
    (TaskIcon, TaskTools, TaskContextMenu); the stage plan's provisional
    name "DockContextMenu.qml" was the P1 applet component this is
    adapted from (the S3.2 renaming precedent — documented in
    S3.4_REPORT.md § F).

    Menu contents (S3.4 + S3.5):

      a pinned, not-running launcher  → "Pin to Dock" never shows;
                                        "Remove from Dock" + move
                                        entries only (unchanged S3.4)
      a single running window         → "Activate Window"
                                        + "Close Window" (when closable)
      a grouped application           → per-window "Activate: <title>"
                                        + "Close: <title>" entries
                                        + "Close All Windows" (with a
                                        confirmation submenu)
      every running item additionally → the S3.4 launcher entries,
                                        separated by a rule

    Identity, not rows (the S3.3 index rule, S3.4/S3.5 form): the host
    captures this item's launcher URLs and its WINDOW SNAPSHOT from
    the delegate's LIVE model data at menu-open time and passes them
    in as plain values. A launcher URL is a stable APPLICATION
    identity; the window snapshot carries one TRANSIENT window id per
    window (the first WinIdList entry — the window's uuid on Wayland,
    meaningful only inside this process, which is exactly how it is
    used: held only for the menu's lifetime, never persisted). Unlike
    rows or model indexes, which the model invalidates whenever it
    re-sorts and re-groups, these two identities survive under the open
    menu — so the menu stores them and nothing else. Every window
    action re-resolves the CURRENT row inside the dispatcher's S3.5
    helpers at ACTION time (TaskTools.js, the same dispatcher the
    S3.3 clicks use); this file never resolves an index of its own.
    The menu additionally CLOSES ITSELF on every structural model
    change (the model guard below), so a stale window list can never
    even be offered — the brief's preferred safety option.

    Launcher identification never goes through names or icon names:
    pinned-ness is decided by TasksModel::launcherPosition() — the
    model's own matcher, which compares URLs the same way the add /
    remove launcher requests do (query items ignored; tasksmodel.h:756,
    launchertasksmodel.cpp:527-537).

    URL semantics (both verified at source level — the reason for the
    distinction the brief asks about; launchertasksmodel.cpp:324-339):

      - ADD uses the row's `LauncherUrl` (tasksmodel.h:694): the
        resolved URL INCLUDING the iconData query item, so a launcher
        created from a window the model could not map to a .desktop
        file still renders a correct icon. Adding an already-pinned
        application is a safe no-op: equal URLs (query-insensitive)
        are merged, never duplicated (launchertasksmodel.cpp:168-180,
        "Merge duplicates").
      - REMOVE uses the row's `LauncherUrlWithoutIcon`
        (tasksmodel.h:707): removal only needs to IDENTIFY the
        launcher, and the without-icon role is the speed-optimization
        read (no fallback icon encoding; abstracttasksmodel.h:43-44).
        Unpinning never touches windows: the remove only drops the
        launcher from the launcher model and re-sorts
        (tasksmodel.cpp:1416-1432) — the application keeps running.

    The menu never touches Plasmoid (the TD-010 leaf boundary, like
    the P1 menu): the dock's edge is passed in by the host, and the
    menu instantiates no model, no timers, nothing animated — its only
    collaborators are the single TasksModel it is handed and the
    ported dispatcher that drives it.
*/

import QtQuick

import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.extras as PlasmaExtras

// S3.5: the ported dispatcher owns every model interaction of the
// window actions (the same relative import the host uses). The menu
// passes plain values in — launcher URLs, transient window ids — and
// never resolves an index of its own; the launcher management below
// keeps making exactly its two native model calls (S3.4 form).
import "../code/TaskTools.js" as TaskTools

// The role enum for the S3.4 reorder's action-time reads (the same
// namespace import TaskTools.js uses).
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
    // S3.5: the open-time window snapshot of the right-clicked
    // application (built by the dispatcher's contextWindowList from the
    // delegate's live row: one plain record per window — the transient
    // window id, the title, the state flags — plus the row's group /
    // closable flags and its human-readable label). Plain data only:
    // never a row, never a model index (the S3.3 index rule; brief
    // S3.5 § 7), and nothing of it is ever persisted anywhere.
    required property var windowSnapshot

    // ---- Derived from the snapshot (menu-open-time state) ----------------
    readonly property var windows: windowSnapshot ? windowSnapshot.windows : []
    readonly property int windowCount: windows.length
    // A group parent always carries two or more children (the grouping
    // proxy only forms one for 2+ same-app windows) — so "one window in
    // the snapshot" means a plain single-window row, and the group
    // section below requires the group flag itself, never a bare count.
    readonly property bool isGroup: windowSnapshot && windowSnapshot.isGroupParent === true
    readonly property bool singleWindow: !menu.isGroup && menu.windowCount === 1
    // Human-readable application label for the confirmation question —
    // DISPLAY ONLY; identity stays the launcher URL / window id, never
    // a name.
    readonly property string appLabel: windowSnapshot && windowSnapshot.appLabel
        ? windowSnapshot.appLabel.toString() : ""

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
    // stays instantiated between right-clicks — and the S3.5 window
    // entries created below are QObject children of this menu, so they
    // die with it on every close.
    onStatusChanged: {
        if (status === PlasmaExtras.Menu.Closed) {
            menu.destroy();
        }
    }

    // ---- S3.5: the model guard -------------------------------------------
    // A window may close, a new one may appear or a group may break apart
    // while this menu is open. The brief's § 7 preferred safety option:
    // CLOSE the menu on every structural model change, so a stale window
    // list can never be offered at all (and the next right-click lists
    // the current state fresh). Non-structural data changes (titles,
    // states) leave the menu open — safe by construction, because every
    // window action re-resolves its target inside the dispatcher at
    // click time anyway (§ E of the header); only labels could grow
    // stale, never actions. Event-driven only: nothing runs until the
    // model actually changes. The Connections object is a property —
    // upstream form ("Cannot have 'Connections' as child of
    // PlasmaExtras.Menu", upstream ContextMenu.qml comment).
    readonly property Connections modelGuard: Connections {
        target: menu.tasksModel

        function onRowsInserted(): void { menu.close(); }
        function onRowsRemoved(): void { menu.close(); }
        function onModelReset(): void { menu.close(); }
        function onLayoutChanged(): void { menu.close(); }
    }

    // ---- S3.5: single running window -------------------------------------
    // Visible only when the snapshot holds exactly one window of a
    // non-grouped application (a pinned, not-running launcher reports no
    // windows at all — no window action for it, brief § 5).
    PlasmaExtras.MenuItem {
        id: activateItem

        visible: menu.singleWindow
        text: i18n("Activate Window")

        onClicked: TaskTools.activateWindow(menu.windows[0].winId,
                                            menu.tasksModel)
    }

    PlasmaExtras.MenuItem {
        id: closeItem

        visible: menu.singleWindow
        // The model's own capability flag: the window declares whether a
        // close request is available for it (the verified role semantics).
        enabled: menu.singleWindow && menu.windowSnapshot.isClosable === true
        text: i18n("Close Window")
        icon: "window-close"

        onClicked: TaskTools.closeWindow(menu.windows[0].winId,
                                         menu.tasksModel)
    }

    // ---- S3.5: grouped applications ---------------------------------------
    // A group parent gets a per-window section: the dynamic entries are
    // built once, at menu-open time, in buildWindowSection() below (which
    // inserts every entry before closeAllItem — the verified upstream
    // dynamic-menu mechanics: Qt.createQmlObject a PlasmaExtras.MenuItem
    // parented to THIS menu, then position it with addMenuItem(item,
    // before), the documented invocable; libplasma qmenu.h). A group with
    // fewer than two listed windows shows nothing here (it cannot act on
    // windows it cannot resolve).

    PlasmaExtras.MenuItem {
        id: closeAllItem

        visible: menu.isGroup && menu.windowCount > 0
        // The group's aggregated capability flag: the grouping proxy
        // reports a group closable only when every child is (the verified
        // source) — so the entry is offered only when it can do what it
        // says.
        enabled: menu.isGroup && menu.windowSnapshot.isClosable === true
        text: i18n("Close All Windows")
        icon: "window-close"

        // The confirmation step (brief § 6.3) — one small extra click with
        // the existing menu API, in the verified upstream nested-menu
        // form: a PlasmaExtras.Menu declared inside this item with its
        // visualParent set to this item's ACTION becomes that item's
        // submenu (libplasma qmenu.cpp setVisualParent: the action gains
        // this menu — the exact mechanism of the upstream task manager's
        // own "Move to Desktop" submenu). It is a property of this item,
        // so it lives and dies with this menu (no lifecycle of its own,
        // nothing accumulates); the count in the question is exact
        // because the model guard above closes the whole menu on every
        // structural change, so the open-time window list cannot grow
        // stale while the menu is open.
        readonly property PlasmaExtras.Menu confirmMenu: PlasmaExtras.Menu {
            id: closeAllConfirmMenu

            visualParent: closeAllItem.action

            PlasmaExtras.MenuItem {
                section: true

                // The question names the count and the application, so the
                // step clearly says that ALL windows of THIS application
                // will be asked to close (brief § 6.3).
                text: menu.appLabel !== ""
                    ? i18np("Close all %1 window of %2?",
                            "Close all %1 windows of %2?",
                            menu.windowCount, menu.appLabel)
                    : i18np("Close all %1 window?",
                            "Close all %1 windows?", menu.windowCount)
            }

            PlasmaExtras.MenuItem {
                text: i18n("Yes, close all windows")
                icon: "window-close"

                onClicked: TaskTools.closeAllWindows(menu.windowIds(),
                                                     menu.tasksModel)
            }

            PlasmaExtras.MenuItem {
                // The explicit way out: choosing it simply closes the
                // menu — no close request is sent (runtime matrix row).
                text: i18n("Cancel")
            }
        }
    }

    // ---- Separator between the window section and the launcher section ---
    // Only when the item actually offers window actions (a pure launcher
    // menu stays exactly the S3.4 form).
    PlasmaExtras.MenuItem {
        separator: true
        visible: activateItem.visible || closeAllItem.visible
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
    // The remove identifies the launcher by URL and removes it from the
    // launcher model only; the application's windows are untouched and
    // keep running (the no-termination guarantee).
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

    // ---- S3.5: the dynamic per-window section of a grouped application ---
    // Built ONCE, in Component.onCompleted of this menu (the host applies
    // the initial properties — including the window snapshot — before
    // onCompleted runs, and calls openRelative() only after that returns,
    // so the native menu is complete when it opens). Every created entry
    // is QObject-parented to THIS menu and therefore dies with it on the
    // destroy-on-Closed lifecycle — repeated open/close cycles cannot
    // accumulate objects. Each entry carries its window's transient id in
    // a per-entry closure and passes it to the dispatcher at CLICK time,
    // which re-resolves the CURRENT target — never the other way around
    // (no index is ever stored; brief § 7).
    function newMenuItem(): var {
        return Qt.createQmlObject(`
            import org.kde.plasma.extras as PlasmaExtras

            PlasmaExtras.MenuItem {}
        `, menu);
    }

    function buildWindowSection(): void {
        if (!menu.isGroup || menu.windowCount < 2) {
            return;
        }

        // A readable, distinguishing label per window (brief § 6.2): the
        // window title; empty titles fall back to a positional name,
        // identical titles get a positional suffix, and a minimized
        // window is marked — entries stay distinguishable where the
        // model data does not distinguish them.
        const titleCounts = {};
        for (let i = 0; i < menu.windowCount; ++i) {
            const title = menu.windows[i].title.toString();
            titleCounts[title] = (titleCounts[title] || 0) + 1;
        }

        const header = menu.newMenuItem();
        header.section = true;
        header.text = i18n("Windows");
        menu.addMenuItem(header, closeAllItem);

        for (let i = 0; i < menu.windowCount; ++i) {
            const record = menu.windows[i];
            const label = menu.windowLabel(record, i, titleCounts);

            const activateEntry = menu.newMenuItem();
            activateEntry.text = i18n("Activate: %1", label);
            activateEntry.clicked.connect(function () {
                TaskTools.activateWindow(record.winId, menu.tasksModel);
            });
            menu.addMenuItem(activateEntry, closeAllItem);

            const closeEntry = menu.newMenuItem();
            closeEntry.text = i18n("Close: %1", label);
            closeEntry.icon = "window-close";
            closeEntry.enabled = record.isClosable === true;
            closeEntry.clicked.connect(function () {
                TaskTools.closeWindow(record.winId, menu.tasksModel);
            });
            menu.addMenuItem(closeEntry, closeAllItem);
        }
    }

    function windowLabel(record, index, titleCounts): string {
        let label = record.title.toString();

        if (label === "") {
            label = i18n("Window %1", index + 1);
        } else if (titleCounts[label] > 1) {
            label += " — " + (index + 1);
        }

        if (record.isMinimized === true) {
            label += " — " + i18n("Minimized");
        }

        return label;
    }

    // The transient window ids of the open-time snapshot — the identity
    // list Close All passes to the dispatcher (which resolves the CURRENT
    // group row from any window still alive; § D of the report).
    function windowIds(): var {
        const ids = [];
        for (let i = 0; i < menu.windowCount; ++i) {
            ids.push(menu.windows[i].winId);
        }
        return ids;
    }

    Component.onCompleted: {
        buildWindowSection();
    }

    // ---- The reorder (rows re-resolved at ACTION time) ---------------------
    // The menu can be open for seconds while the model changes under it
    // (windows open and close, apps group and ungroup, launchers are added
    // or removed elsewhere), so NOTHING captured at open time is trusted
    // for row math. The verified-safe procedure, adapted to the actual API
    // (every step re-reads the model; documented in S3.4_REPORT.md § D):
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
