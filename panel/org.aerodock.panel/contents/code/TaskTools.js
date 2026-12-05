/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later

    AeroDock — TaskTools: the S3.3 interaction subset of KDE Plasma's
    task-manager TaskTools.js, ported for application launching and
    window interaction, plus the S3.5 context-menu window helpers.

    Source of truth: plasma-desktop, applets/taskmanager/qml/code/
    TaskTools.js — verified against the Plasma 6.8 series (the project
    target) and re-checked against current upstream master (blob
    b545903, 2026-12-05: the activateTask / groupTopTask logic below
    is identical there).

    Ported, line-faithful where possible:
      - activateTask(): the plain-left-click dispatcher (upstream
        activateTask; the group branch is the upstream default
        groupedTaskVisualization === 0 "cycle" behavior, main.xml:33-36);
      - groupTopTask(): the most-recently-used child picker for group
        clicks (upstream groupTopTask, verbatim logic);
      - requestNewInstance(): the new-instance request behind the
        middle-click and Shift+left-click gestures (upstream
        TaskTools.js:120-123 and the default middleClickAction —
        main.xml:109-120 plus backend.h MiddleClickAction).

    S3.5 additions (the context-menu window helpers, brief S3.5 § 5–§ 7):
      - contextWindowList(): the one-shot OPEN-time snapshot of the
        right-clicked application's windows (plain records — the group
        children enumerated through the verified child-index form
        makeModelIndex(row, childRow), exactly how the upstream
        group code enumerates its children);
      - windowIndexFor()/windowRowFor(): the synchronous ACTION-time
        resolvers that map one transient window id back to the
        CURRENT row / child row;
      - activateWindow()/closeWindow()/closeAllWindows(): the menu's
        window actions, built on the resolvers.

    Deliberately NOT ported (outside the project scope): the group
    tooltip / window-view / group-popup options (the upstream popup
    window UI — the plan's § 14.8 puts it into S4/S5; S3.5 covers
    grouped windows through the context menu only), delegate-geometry
    publishing for window thumbnails (AeroDock has none), the
    wheel-based task cycling of the upstream dispatcher, the upstream
    context-menu construction itself (the AeroDock menu lives in
    TaskContextMenu.qml).

    Deltas vs upstream (each verified at source level, documented in
    S3.3_REPORT.md § B / § C):

      1. The API takes the delegate's CURRENT row instead of a
         pre-resolved model index: every index is derived HERE,
         synchronously at click time through
         tasksModel.makeModelIndex(row[, childRow]), consumed
         immediately and never stored (the TasksModel re-sorts and
         re-groups dynamically, so a stored row or index would go
         stale between events).
      2. Startup rows return early — a click must not launch a
         duplicate instance of an application that is already
         starting. Upstream reaches the same no-op inside the model
         (the base AbstractTasksModel request methods do nothing and
         the startup models add no override — abstracttasksmodel.h:
         110-119); the guard states that contract explicitly (the
         plan § 9.3: "IsStartup rows: no action").
      3. Group-parent activation resolves CHILD indexes — a verified
         necessity, not a style choice: the grouping proxy ignores
         requests aimed at group-parent rows
         (taskgroupingproxymodel.cpp:938-947).
      4. "Click the active window = minimize" is unconditional (the
         dock convention). Upstream gates it on the
         minimizeActiveTaskOnClick configuration (default true —
         main.xml:145-148); AeroDock hard-codes the default for S3
         (plan § 9.3) — the settings page arrives with S4.

    Why the new-instance gestures call the model's requestNewInstance
    unconditionally, exactly like upstream: the request is safe for
    every row type — launcher rows launch the application
    (LauncherTasksModel resolves both request methods into runApp,
    launchertasksmodel.cpp:574-586), window rows run the application
    again (WaylandTasksModel::requestNewInstance — the second start of
    a single-window application is handled by the application itself),
    group-parent rows map to the first child
    (taskgroupingproxymodel.cpp:578-581), startup rows no-op in the
    base classes, and TasksModel rejects invalid indexes
    (tasksmodel.cpp:1489-1501) — so no gesture can produce an error.
    The model's CanLaunchNewInstance role is respected where the model
    itself uses it: it gates the "Open New Window" entry of the task
    manager's right-click menu (verified at source level — the exact
    upstream citation is in S3.3_REPORT.md § C) and will gate
    AeroDock's S3.4 menu.
*/

.pragma library

.import org.kde.taskmanager as TaskManager
.import org.kde.plasma.core as PlasmaCore // Needed by TaskManager

// Qt::DisplayRole — the role the window models serve the WINDOW TITLE
// on (verified in the project research copy: the Plasma 6.8
// waylandtasksmodel.cpp data() serves window->title() for this role,
// and the upstream backend reads window titles the same way). The
// value itself is verified against the actual Qt 6 runtime (a Qt 6
// install reports DisplayRole == 0, DecorationRole == 1,
// UserRole == 256; Qt public enum values are stable across the Qt 6
// series). The TasksModel data() invocable takes the raw role number
// (abstracttasksmodel.h:29-38 — "for use with the TasksModel::data
// invocable"), hence one named constant instead of a bare literal.
const QtDisplayRole = 0;

// The plain-left-click dispatcher (upstream TaskTools.js activateTask,
// groupedTaskVisualization === 0 — the default group behavior: cycle
// through the group's tasks). Receives the delegate's live row and
// model data; resolves every index at click time (header note 1).
function activateTask(row, model, modifiers, tasksModel)
{
    // Shift + left click: start a new instance of the application
    // instead of activating it — early return, so this gesture can
    // never also run the normal activation path (upstream
    // TaskTools.js:120-123).
    if (modifiers & Qt.ShiftModifier) {
        requestNewInstance(row, tasksModel);
        return;
    }

    // A startup entry: the application is already launching — a click
    // must not launch a duplicate instance (header note 2).
    if (model.IsStartup) {
        return;
    }

    // A grouped application: activate one CHILD window (header note
    // 3) — the verified upstream semantics (TaskTools.js:129-173).
    if (model.IsGroupParent) {
        const parentIndex = tasksModel.makeModelIndex(row);
        let childTaskList = [];

        for (let i = 0; i < tasksModel.rowCount(parentIndex); ++i) {
            childTaskList.push(tasksModel.makeModelIndex(row, i));
        }

        // If one of the group's children is the active task, activate
        // the next child in model order (wrapping around), so the
        // cycle order does not change with every click.
        if (childTaskList.some(childIndex =>
                tasksModel.data(childIndex, TaskManager.AbstractTasksModel.IsActive))) {
            for (let j = 0; j < childTaskList.length; ++j) {
                if (tasksModel.data(childTaskList[j],
                                     TaskManager.AbstractTasksModel.IsActive)) {
                    // Found the current task. Activate the next one.
                    let nextTask = j + 1;
                    if (nextTask >= childTaskList.length) {
                        nextTask = 0;
                    }
                    tasksModel.requestActivate(childTaskList[nextTask]);
                    break;
                }
            }
        } else {
            // The active task is from a different application:
            // switch to the group's most recently used window; if none
            // was ever active, the LastActivated attribute is unset on
            // every child — fall back to the top of the stacking
            // order.
            let topTaskIndex = groupTopTask(childTaskList,
                                            TaskManager.AbstractTasksModel.LastActivated,
                                            tasksModel);

            if (topTaskIndex === undefined) {
                topTaskIndex = groupTopTask(childTaskList,
                                            TaskManager.AbstractTasksModel.StackingOrder,
                                            tasksModel);
            }

            tasksModel.requestActivate(topTaskIndex);
        }

        return;
    }

    const index = tasksModel.makeModelIndex(row);

    // A minimized window: restore it, then activate it (upstream
    // TaskTools.js:210-212 — the same two-request sequence).
    if (model.IsMinimized) {
        tasksModel.requestToggleMinimized(index);
        tasksModel.requestActivate(index);
        return;
    }

    // The already-active window: minimize it — the dock convention
    // (header note 4).
    if (model.IsActive) {
        tasksModel.requestToggleMinimized(index);
        return;
    }

    // Everything else — an inactive window (raise) or a pinned
    // launcher (launch): one native request covers both (the launcher
    // model resolves activation into a launch,
    // launchertasksmodel.cpp:574-586).
    tasksModel.requestActivate(index);
}

// The most-recently-used picker for group clicks: the child index with
// the maximum value of the given attribute, or undefined when no child
// reports it (upstream TaskTools.js groupTopTask, verbatim logic).
function groupTopTask(childTaskList, attribute, tasksModel)
{
    let topAttribute = -1;
    let topTaskIndex = undefined;

    for (let task = 0; task < childTaskList.length; ++task) {
        const taskAttribute = tasksModel.data(childTaskList[task], attribute);

        if (taskAttribute !== undefined && taskAttribute > topAttribute) {
            topAttribute = taskAttribute;
            topTaskIndex = childTaskList[task];
        }
    }

    return topTaskIndex;
}

// The new-instance request behind the middle-click and Shift+left-
// click gestures. Resolves the row's index at click time and forwards
// to the model's native request (see the header note for why this is
// unconditional, exactly like upstream).
function requestNewInstance(row, tasksModel)
{
    tasksModel.requestNewInstance(tasksModel.makeModelIndex(row));
}

// ---- S3.5: the context-menu window helpers ------------------------------
// The S3.5 context menu lists a grouped application's individual
// windows and offers per-window Activate / Close plus a group Close
// All (brief S3.5 § 5–§ 6). Everything below follows the S3.3 index
// rule (brief S3.5 § 7): no function stores a QModelIndex, a row or a
// window id anywhere — the host captures plain data at menu-OPEN
// time, and every action re-reads the CURRENT model synchronously at
// click time, because the TasksModel re-sorts and re-groups
// dynamically while a menu is open.

// The one-shot OPEN-time snapshot of the right-clicked application's
// windows (plain records, never indexes): a group parent enumerates
// its children through the verified child form
// makeModelIndex(row, childRow); a single window row reports itself;
// a pinned, not-running launcher reports nothing (the menu then shows
// no window actions at all — brief S3.5 § 5). Also carries the
// row-level group / closable flags and the human-readable application
// label (display only — identity remains the launcher URL and the
// window id, never a name).
function contextWindowList(row, model, tasksModel)
{
    let windows = [];

    if (model.IsGroupParent) {
        const parentIndex = tasksModel.makeModelIndex(row);

        for (let i = 0; i < tasksModel.rowCount(parentIndex); ++i) {
            const record = windowRecordAt(tasksModel.makeModelIndex(row, i),
                                           i, tasksModel);
            if (record !== null) {
                windows.push(record);
            }
        }
    } else if (model.IsWindow) {
        const record = windowRecordAt(tasksModel.makeModelIndex(row),
                                      0, tasksModel);
        if (record !== null) {
            windows.push(record);
        }
    }

    return {
        "windows": windows,
        "isGroupParent": model.IsGroupParent === true,
        "isClosable": model.IsClosable === true,
        "appLabel": (model.AppName || model.display || "").toString()
    };
}

// One plain window record for the menu to render: the TRANSIENT
// window id (the first WinIdList entry — the window's uuid on
// Wayland, waylandtasksmodel.cpp: "QVariantList{window->uuid}"; useful
// only within the same process, which is exactly how it is used: held
// in the menu's open-time snapshot and re-resolved at click time,
// never persisted anywhere), the window title (Qt::DisplayRole — the
// QtDisplayRole constant above) and the verified state flags.
// Returns null for a row without a window id (cannot happen for the
// window rows the models produce; the caller skips such records, so a
// broken row can never grow menu actions that cannot resolve).
function windowRecordAt(taskIndex, position, tasksModel)
{
    const winIds = tasksModel.data(taskIndex,
        TaskManager.AbstractTasksModel.WinIdList);

    if (!winIds || winIds.length === 0) {
        return null;
    }

    return {
        "winId": winIds[0],
        "title": tasksModel.data(taskIndex, QtDisplayRole) || "",
        "isMinimized": tasksModel.data(taskIndex,
            TaskManager.AbstractTasksModel.IsMinimized) === true,
        "isActive": tasksModel.data(taskIndex,
            TaskManager.AbstractTasksModel.IsActive) === true,
        "isClosable": tasksModel.data(taskIndex,
            TaskManager.AbstractTasksModel.IsClosable) === true,
        "position": position
    };
}

// The CURRENT top-level row holding the given window id, or -1: group
// parents match through their AGGREGATED WinIdList (the grouping
// proxy concatenates every child's ids — the verified source), every
// other window row through its own single id. Called at ACTION time
// only; the result is consumed in the same synchronous call.
function windowRowFor(winId, tasksModel)
{
    for (let row = 0; row < tasksModel.count; ++row) {
        const winIds = tasksModel.data(tasksModel.makeModelIndex(row),
            TaskManager.AbstractTasksModel.WinIdList);

        if (winIds && winIds.indexOf(winId) !== -1) {
            return row;
        }
    }

    return -1;
}

// Resolve the CURRENT index of one specific window by its transient
// id — a one-shot synchronous scan at ACTION time (a window may be
// gone, and rows shift, while the menu is open — never trust the
// open-time rows). A matching group parent is descended into its
// CURRENT children to locate the exact child (a group parent's own
// aggregate cannot address one window); any other matching row IS the
// window. Returns undefined when the window no longer exists — every
// caller then does nothing, so a stale menu entry can never act on a
// different window.
function windowIndexFor(winId, tasksModel)
{
    const row = windowRowFor(winId, tasksModel);

    if (row === -1) {
        return undefined;
    }

    const rowIndex = tasksModel.makeModelIndex(row);

    if (tasksModel.data(rowIndex,
            TaskManager.AbstractTasksModel.IsGroupParent) !== true) {
        return rowIndex;
    }

    for (let child = 0; child < tasksModel.rowCount(rowIndex); ++child) {
        const childIndex = tasksModel.makeModelIndex(row, child);
        const winIds = tasksModel.data(childIndex,
            TaskManager.AbstractTasksModel.WinIdList);

        if (winIds && winIds.indexOf(winId) !== -1) {
            return childIndex;
        }
    }

    return undefined;
}

// ---- the S3.5 menu actions (all resolve at click time) -----------------

// Activate one specific window — and restore it first when it is
// minimized (the same two-request semantics the S3.3 left click
// applies to a minimized window).
function activateWindow(winId, tasksModel)
{
    const index = windowIndexFor(winId, tasksModel);

    if (index === undefined) {
        return; // the window closed while the menu was open — no-op
    }

    if (tasksModel.data(index,
            TaskManager.AbstractTasksModel.IsMinimized) === true) {
        tasksModel.requestToggleMinimized(index);
    }

    tasksModel.requestActivate(index);
}

// Close one specific window — one normal close request through the
// native API (tasksmodel.h:789, Q_INVOKABLE; the Wayland window model
// forwards it as window->close(), a normal close — nothing ever
// terminates a process).
function closeWindow(winId, tasksModel)
{
    const index = windowIndexFor(winId, tasksModel);

    if (index === undefined) {
        return; // the window closed while the menu was open — no-op
    }

    tasksModel.requestClose(index);
}

// Close ALL windows of the selected group: resolves the CURRENT
// top-level row of any window still listed and issues ONE requestClose
// on it. On a group-parent row that request IS the model's native
// close-all — the grouping proxy forwards a group-parent close to
// every child window, back to front (the verified source; the upstream
// task manager's own "Close All" menu entry makes exactly this
// call). A row that has since become a single window receives its one
// close. Windows of other applications are never touched, nothing is
// forced, and when every listed window is already gone the loop finds
// no row and nothing happens.
function closeAllWindows(winIds, tasksModel)
{
    for (let i = 0; i < winIds.length; ++i) {
        const row = windowRowFor(winIds[i], tasksModel);

        if (row !== -1) {
            tasksModel.requestClose(tasksModel.makeModelIndex(row));
            return;
        }
    }
}
