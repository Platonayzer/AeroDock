/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later

    AeroDock — TaskTools: the S3.3 interaction subset of KDE Plasma's
    task-manager TaskTools.js, ported for application launching and
    window interaction.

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

    Deliberately NOT ported (outside the S3.3 scope): the group tooltip
    / window-view / group-dialog options (S3.5), delegate-geometry
    publishing for previews (AeroDock has none), the wheel-based task
    cycling of the upstream dispatcher (excluded by the stage brief),
    context-menu construction (S3.4).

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
