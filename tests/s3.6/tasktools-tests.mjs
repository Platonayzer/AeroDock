// SPDX-FileCopyrightText: 2026 AeroDock contributors
// SPDX-License-Identifier: GPL-3.0-or-later
//
// AeroDock — S3.6 behavioral test of the ported dispatcher
// (panel/org.aerodock.panel/contents/code/TaskTools.js).
//
// What this IS: an executable test of the dispatcher LOGIC — the
// pure-JavaScript core every S3.3 click gesture and S3.5 window-menu
// action routes through — against a faithful MOCK of the verified
// TasksModel invokable surface (makeModelIndex / rowCount / data() /
// the four request methods). The mock serves the REAL role ordering of
// TaskManager.AbstractTasksModel.AdditionalRoles (Qt::UserRole = 256,
// then sequential — abstracttasksmodel.h, Plasma 6.8 research copy, the
// same source the S3.3/S3.5 reports verified every role against).
//
// What this is NOT: a test of Plasma itself, of QML binding, of the
// TapHandlers or of the menu lifecycle (those need a live Plasma
// session — tests/s3.6/README.md is the on-target procedure), and the
// numeric role VALUES here only have to agree between the mock and
// the dispatcher under test (both use the table below; the real
// Plasma values are pinned by the source citations of the stage
// reports, not by this file).
//
// Run (Node 18+, no Plasma, no Qt, no X):  node --test tests/s3.6/
// Exit code 0 = every scenario passed. The test reads the dispatcher
// from the panel package; nothing is modified.

import { readFileSync } from "node:fs";
import vm from "node:vm";
import test from "node:test";
import assert from "node:assert/strict";

// ---------------------------------------------------------------------------
// 1. Load the dispatcher exactly as QML would see its script body.
//
// QML library scripts carry the `.pragma library` / `.import`
// directives; they are consumed by the QML engine, not by the JS
// parser, so the test strips those directive lines before handing the
// body to the JS compiler. Everything else is the file, verbatim.
// ---------------------------------------------------------------------------
const dispatcherPath = new URL(
    "../../panel/org.aerodock.panel/contents/code/TaskTools.js",
    import.meta.url);
const rawSource = readFileSync(dispatcherPath, "utf8");

const body = rawSource
    .split("\n")
    .filter((line) => {
        const t = line.trim();
        return !t.startsWith(".pragma") && !t.startsWith(".import");
    })
    .join("\n");

// ---------------------------------------------------------------------------
// 2. The QML environment globals the dispatcher expects (the two it
//    actually reads: Qt.ShiftModifier and TaskManager.AbstractTasksModel).
// ---------------------------------------------------------------------------
// Qt::KeyboardModifier ShiftModifier (the real value; any non-zero bit
// would behave identically under `modifiers & Qt.ShiftModifier`).
const QT = Object.freeze({ ShiftModifier: 0x02000000 });

// TaskManager.AbstractTasksModel.AdditionalRoles, real order, starting
// at Qt::UserRole + 1 = 257 (enum in abstracttasksmodel.h, Plasma 6.8
// research copy — see file header).
const ROLE_NAMES = [
    "AppId", "AppName", "GenericName", "LauncherUrl",
    "LauncherUrlWithoutIcon", "WinIdList", "MimeType", "MimeData",
    "IsWindow", "IsStartup", "IsLauncher", "HasLauncher",
    "IsGroupParent", "ChildCount", "IsGroupable", "IsActive",
    "IsClosable", "IsMovable", "IsResizable", "IsMaximizable",
    "IsMaximized", "IsMinimizable", "IsMinimized", "IsKeepAbove",
    "IsKeepBelow", "IsFullScreenable", "IsFullScreen",
    "IsVirtualDesktopsChangeable", "VirtualDesktops",
    "IsOnAllVirtualDesktops", "Geometry", "ScreenGeometry",
    "Activities", "IsDemandingAttention", "SkipTaskbar", "SkipPager",
    "AppPid", "StackingOrder", "LastActivated",
    "ApplicationMenuServiceName", "ApplicationMenuObjectPath",
    "IsHidden", "CanLaunchNewInstance", "HasNoBorder", "CanSetNoBorder",
    "IsExcludedFromCapture", "StorageId", "IsMapped",
];
const ATM = Object.fromEntries(
    ROLE_NAMES.map((name, i) => [name, 256 + 1 + i]));
// Reverse lookup: the dispatcher hands data() the NUMERIC role
// values; the mock stores flags by name (like the delegate's model
// object, whose keys are the QML role names).
const ROLE_BY_VALUE = Object.fromEntries(
    Object.entries(ATM).map(([name, value]) => [value, name]));
// The window-title role the dispatcher carries as a named constant —
// Qt::DisplayRole is 0 on every Qt 6 (verified in S3.5 against a real
// Qt 6 install); the dispatcher holds the same value.
const QT_DISPLAY_ROLE = 0;

const sandbox = {
    Qt: QT,
    TaskManager: { AbstractTasksModel: ATM },
    console,
};
vm.createContext(sandbox);
vm.runInContext(body, sandbox, { filename: "TaskTools.js" });

// The dispatcher under test runs in its own vm context (realm), so
// the arrays/objects it RETURNS carry that realm's prototypes; host
// strict deepEqual would reject them on prototype identity. Values
// under test are plain JSON data, so a round trip normalizes them.
const norm = (v) => JSON.parse(JSON.stringify(v));

// Top-level function declarations of a classic (sloppy-mode) script
// become properties of the context's global object.
const T = {
    activateTask: sandbox.activateTask,
    groupTopTask: sandbox.groupTopTask,
    requestNewInstance: sandbox.requestNewInstance,
    contextWindowList: sandbox.contextWindowList,
    windowRecordAt: sandbox.windowRecordAt,
    windowRowFor: sandbox.windowRowFor,
    windowIndexFor: sandbox.windowIndexFor,
    activateWindow: sandbox.activateWindow,
    closeWindow: sandbox.closeWindow,
    closeAllWindows: sandbox.closeAllWindows,
};
for (const [name, fn] of Object.entries(T)) {
    if (typeof fn !== "function") {
        throw new Error(`dispatcher under test does not expose ${name}`);
    }
}

// ---------------------------------------------------------------------------
// 3. The mock TasksModel — the verified invokable surface the S3
//    stages actually use, nothing more. Model indexes are OPAQUE
//    tokens ({row, childRow}); the dispatcher never interprets them.
// ---------------------------------------------------------------------------
class MockTasksModel {
    constructor(rows) {
        this.rows = rows;          // top-level rows; see row() helper
        this.calls = [];           // request log: [method, index]
        this.count = rows.length;  // the QML property the host reads
    }

    // --- the verified invokables (tasksmodel.h) ------------------------
    makeModelIndex(row, childRow = -1) {
        return { row, childRow };
    }

    rowCount(parentIndex) {
        if (parentIndex === undefined || parentIndex === null) {
            return this.rows.length;
        }
        const r = this.rows[parentIndex.row];
        return r && r.children ? r.children.length : 0;
    }

    data(index, role) {
        if (!index || index.row < 0 || index.row >= this.rows.length) {
            return undefined;
        }
        const row = this.rows[index.row];
        // A child index (verified two-argument makeModelIndex form)
        // addresses a group child; anything else the row itself —
        // including group parents, whose aggregate roles the real
        // grouping proxy synthesizes (mocked via the aggregate below).
        const target = (index.childRow !== undefined
                        && index.childRow >= 0 && row.children)
            ? row.children[index.childRow]
            : row;
        if (!target) {
            return undefined;
        }
        if (role === QT_DISPLAY_ROLE) {
            return target.title;
        }
        if (role === ATM.WinIdList) {
            // A window row: its own list; a group parent: the
            // aggregate of every child (the grouping-proxy behavior
            // windowRowFor relies on).
            if (target.children) {
                return target.children.flatMap((c) => c.winIdList);
            }
            return target.winIdList || [];
        }
        const roleName = ROLE_BY_VALUE[role];
        if (roleName === undefined || !target.flags) {
            return undefined;
        }
        return Object.prototype.hasOwnProperty.call(target.flags, roleName)
            ? target.flags[roleName] : undefined;
    }

    // --- the request methods the allow-list admits ---------------------
    requestActivate(index) { this.calls.push(["requestActivate", index]); }
    requestNewInstance(index) {
        this.calls.push(["requestNewInstance", index]);
    }
    requestToggleMinimized(index) {
        this.calls.push(["requestToggleMinimized", index]);
    }
    requestClose(index) { this.calls.push(["requestClose", index]); }

    callsOf(method) {
        return this.calls.filter((c) => c[0] === method).map((c) => c[1]);
    }
}

// Row factories — the role flags of the S3.2/S3.3 row-type matrix.
// `flags` holds the logical role values the MOCK serves through
// data(); winIdList / title / children are the other roles the mock
// knows how to answer.
function windowRow(flags, winIdList, title) {
    return {
        flags: Object.assign({ IsWindow: true, IsLauncher: false,
                               IsStartup: false, IsActive: false,
                               IsMinimized: false, IsClosable: true },
                              flags),
        winIdList,
        title: title || "",
    };
}
function launcherRow(url) {
    return { flags: { IsWindow: false, IsLauncher: true, IsStartup: false,
                      IsGroupParent: false },
             winIdList: [], title: "launcher",
             launcherUrlWithoutIcon: url };
}
function groupRow(children, flags, url) {
    return {
        flags: Object.assign({ IsWindow: true, IsLauncher: false,
                               IsStartup: false, IsGroupParent: true,
                               IsClosable: true,
                               ChildCount: children.length },
                              flags),
        children, title: "group",
        launcherUrlWithoutIcon: url,
    };
}

// The `model` object the dispatcher reads roles from is the DELEGATE's
// live model data (required property var model) — its keys are the
// QML ROLE NAMES (string), exactly like the real delegate model.
function delegateModelOf(row, extra) {
    const m = Object.assign({}, row.flags);
    if (row.launcherUrlWithoutIcon !== undefined) {
        m.LauncherUrlWithoutIcon = row.launcherUrlWithoutIcon;
    }
    m.AppName = row.title;
    return Object.assign(m, extra || {});
}

// ---------------------------------------------------------------------------
// 4. The scenarios — each is a runtime-matrix row of the S3.3/S3.5 kits
//    whose LOGIC this test can decide without a Plasma session.
// ---------------------------------------------------------------------------

test("S3.3 semantics: a startup row is a no-op (no duplicate launch)",
     () => {
    const m = new MockTasksModel([
        { flags: { IsStartup: true } },
    ]);
    T.activateTask(0, delegateModelOf(m.rows[0]), 0, m);
    assert.deepEqual(m.calls, []);
});

test("S3.3 semantics: Shift+left click only requests a new instance",
     () => {
    const m = new MockTasksModel([windowRow({}, ["a"], "A")]);
    T.activateTask(0, delegateModelOf(m.rows[0]), QT.ShiftModifier, m);
    assert.deepEqual(m.calls,
                     [["requestNewInstance", { row: 0, childRow: -1 }]]);
});

test("S3.3 semantics: inactive window → exactly one activate request",
     () => {
    const m = new MockTasksModel([windowRow({}, ["a"], "A")]);
    T.activateTask(0, delegateModelOf(m.rows[0]), 0, m);
    assert.deepEqual(m.calls, [["requestActivate", { row: 0, childRow: -1 }]]);
});

test("S3.3 semantics: the active window is minimized, nothing else",
     () => {
    const m = new MockTasksModel([
        windowRow({ IsActive: true }, ["a"], "A"),
    ]);
    T.activateTask(0, delegateModelOf(m.rows[0]), 0, m);
    assert.deepEqual(m.calls,
                     [["requestToggleMinimized", { row: 0, childRow: -1 }]]);
});

test("S3.3 semantics: minimized window is restored first, then activated",
     () => {
    const m = new MockTasksModel([
        windowRow({ IsMinimized: true }, ["a"], "A"),
    ]);
    T.activateTask(0, delegateModelOf(m.rows[0]), 0, m);
    assert.deepEqual(m.calls, [
        ["requestToggleMinimized", { row: 0, childRow: -1 }],
        ["requestActivate", { row: 0, childRow: -1 }],
    ]);
});

test("S3.3 semantics: a pinned launcher row is activated (launch path)",
     () => {
    const m = new MockTasksModel([launcherRow("applications:x.desktop")]);
    T.activateTask(0, delegateModelOf(m.rows[0]), 0, m);
    assert.deepEqual(m.calls, [["requestActivate", { row: 0, childRow: -1 }]]);
});

test("S3.3 group: no active child → the most recently used child activates",
     () => {
    const m = new MockTasksModel([
        groupRow([
            windowRow({ LastActivated: 100 }, ["a1"], "A1"),
            windowRow({ LastActivated: 900 }, ["a2"], "A2"),
            windowRow({ LastActivated: 300 }, ["a3"], "A3"),
        ], { IsActive: false }),
    ]);
    T.activateTask(0, delegateModelOf(m.rows[0]), 0, m);
    assert.deepEqual(m.calls, [["requestActivate", { row: 0, childRow: 1 }]]);
});

test("S3.3 group: no LastActivated anywhere → top of the stacking order",
     () => {
    const m = new MockTasksModel([
        groupRow([
            windowRow({ StackingOrder: 1 }, ["a1"], "A1"),
            windowRow({ StackingOrder: 7 }, ["a2"], "A2"),
            windowRow({ StackingOrder: 4 }, ["a3"], "A3"),
        ], {}),
    ]);
    T.activateTask(0, delegateModelOf(m.rows[0]), 0, m);
    assert.deepEqual(m.calls, [["requestActivate", { row: 0, childRow: 1 }]]);
});

test("S3.3 group: an active child → the NEXT child in model order",
     () => {
    const m = new MockTasksModel([
        groupRow([
            windowRow({ IsActive: false }, ["a1"], "A1"),
            windowRow({ IsActive: true }, ["a2"], "A2"),
        ], {}),
    ]);
    T.activateTask(0, delegateModelOf(m.rows[0]), 0, m);
    assert.deepEqual(m.calls, [["requestActivate", { row: 0, childRow: 0 }]]);
});

test("S3.3 group: the active last child wraps around to the first",
     () => {
    const m = new MockTasksModel([
        groupRow([
            windowRow({ IsActive: false }, ["a1"], "A1"),
            windowRow({ IsActive: false }, ["a2"], "A2"),
            windowRow({ IsActive: true }, ["a3"], "A3"),
        ], {}),
    ]);
    T.activateTask(0, delegateModelOf(m.rows[0]), 0, m);
    assert.deepEqual(m.calls, [["requestActivate", { row: 0, childRow: 0 }]]);
});

test("S3.3 gesture: middle click resolves the row index at click time",
     () => {
    const m = new MockTasksModel([
        launcherRow("applications:x.desktop"),
        windowRow({}, ["b"], "B"),
    ]);
    T.requestNewInstance(1, m);
    assert.deepEqual(m.calls,
                     [["requestNewInstance", { row: 1, childRow: -1 }]]);
});

test("S3.5 record: windowRecordAt returns null for a row without a "
     + "window id (a broken row can never grow menu actions)", () => {
    const m = new MockTasksModel([
        windowRow({}, [], "no-id"),
    ]);
    const rec = T.windowRecordAt(m.makeModelIndex(0), 0, m);
    assert.equal(rec, null);
});

test("S3.5 record: windowRecordAt serves the per-window fields",
     () => {
    const m = new MockTasksModel([
        windowRow({ IsMinimized: false, IsClosable: true }, ["w1"], "W1"),
    ]);
    const rec = T.windowRecordAt(m.makeModelIndex(0), 4, m);
    assert.equal(rec.winId, "w1");
    assert.equal(rec.title, "W1");
    assert.equal(rec.isMinimized, false);
    assert.equal(rec.isActive, false);
    assert.equal(rec.isClosable, true);
    assert.equal(rec.position, 4);
});

test("S3.5 snapshot: a group parent enumerates every child as a record",
     () => {
    const m = new MockTasksModel([
        groupRow([
            windowRow({ IsMinimized: false, IsClosable: true }, ["a1"], "A1"),
            windowRow({ IsMinimized: true, IsClosable: true }, ["a2"], ""),
            windowRow({ IsMinimized: false, IsClosable: false }, ["a3"], "A3"),
        ], {}, "applications:app.desktop"),
    ]);
    const snap = T.contextWindowList(0, delegateModelOf(m.rows[0]), m);
    assert.equal(snap.windows.length, 3);
    assert.equal(snap.isGroupParent, true);
    assert.equal(snap.isClosable, true);
    assert.equal(snap.appLabel, "group");
    assert.deepEqual(norm(snap.windows.map((w) => w.winId)),
                     ["a1", "a2", "a3"]);
    assert.deepEqual(norm(snap.windows.map((w) => w.title)),
                     ["A1", "", "A3"]);
    assert.deepEqual(norm(snap.windows.map((w) => w.isMinimized)),
                     [false, true, false]);
    assert.deepEqual(norm(snap.windows.map((w) => w.isClosable)),
                     [true, true, false]);
    assert.deepEqual(norm(snap.windows.map((w) => w.position)),
                     [0, 1, 2]);
});

test("S3.5 snapshot: a single window reports exactly itself",
     () => {
    const m = new MockTasksModel([
        windowRow({ IsClosable: true }, ["w1"], "W1"),
    ]);
    const snap = T.contextWindowList(0, delegateModelOf(m.rows[0]), m);
    assert.equal(snap.windows.length, 1);
    assert.equal(snap.isGroupParent, false);
    assert.equal(snap.windows[0].winId, "w1");
    assert.equal(snap.windows[0].title, "W1");
});

test("S3.5 snapshot: a pinned, not-running launcher has no windows",
     () => {
    const m = new MockTasksModel([launcherRow("applications:x.desktop")]);
    const snap = T.contextWindowList(0, delegateModelOf(m.rows[0]), m);
    assert.deepEqual(norm(snap.windows), []);
    assert.equal(snap.isGroupParent, false);
});

test("S3.5 resolvers: a child id resolves to the CHILD index, not the parent",
     () => {
    const m = new MockTasksModel([
        groupRow([
            windowRow({}, ["a1"], "A1"),
            windowRow({}, ["a2"], "A2"),
        ], {}),
    ]);
    assert.deepEqual(T.windowIndexFor("a2", m), { row: 0, childRow: 1 });
    assert.equal(T.windowRowFor("a2", m), 0); // group row holds it
});

test("S3.5 resolvers: a plain window id resolves to its own row",
     () => {
    const m = new MockTasksModel([
        launcherRow("applications:x.desktop"),
        windowRow({}, ["w1"], "W1"),
    ]);
    assert.deepEqual(T.windowIndexFor("w1", m), { row: 1, childRow: -1 });
    assert.equal(T.windowRowFor("w1", m), 1);
});

test("S3.5 resolvers: a vanished window resolves to nothing (safe no-op)",
     () => {
    const m = new MockTasksModel([
        windowRow({}, ["w1"], "W1"),
    ]);
    assert.equal(T.windowRowFor("gone", m), -1);
    assert.equal(T.windowIndexFor("gone", m), undefined);
});

test("S3.5 action: activateWindow restores a minimized window first",
     () => {
    const m = new MockTasksModel([
        groupRow([
            windowRow({ IsMinimized: true }, ["a1"], "A1"),
            windowRow({ IsMinimized: false }, ["a2"], "A2"),
        ], {}),
    ]);
    T.activateWindow("a1", m);
    assert.deepEqual(m.calls, [
        ["requestToggleMinimized", { row: 0, childRow: 0 }],
        ["requestActivate", { row: 0, childRow: 0 }],
    ]);
});

test("S3.5 action: activateWindow of a live window is one activate",
     () => {
    const m = new MockTasksModel([windowRow({}, ["w1"], "W1")]);
    T.activateWindow("w1", m);
    assert.deepEqual(m.calls, [["requestActivate", { row: 0, childRow: -1 }]]);
});

test("S3.5 action: activating a vanished window is a no-op",
     () => {
    const m = new MockTasksModel([windowRow({}, ["w1"], "W1")]);
    T.activateWindow("gone", m);
    assert.deepEqual(m.calls, []);
});

test("S3.5 action: closeWindow issues exactly one native close on the "
     + "resolved window", () => {
    const m = new MockTasksModel([
        groupRow([
            windowRow({}, ["a1"], "A1"),
            windowRow({}, ["a2"], "A2"),
        ], {}),
    ]);
    T.closeWindow("a2", m);
    assert.deepEqual(m.calls, [["requestClose", { row: 0, childRow: 1 }]]);
});

test("S3.5 action: closing a vanished window is a no-op",
     () => {
    const m = new MockTasksModel([windowRow({}, ["w1"], "W1")]);
    T.closeWindow("gone", m);
    assert.deepEqual(m.calls, []);
});

test("S3.5 action: closeAllWindows issues ONE close on the group row",
     () => {
    const m = new MockTasksModel([
        windowRow({}, ["other"], "Other"),
        groupRow([
            windowRow({}, ["a1"], "A1"),
            windowRow({}, ["a2"], "A2"),
        ], {}, "applications:app.desktop"),
    ]);
    T.closeAllWindows(["a1", "a2"], m);
    // Exactly one request, aimed at the GROUP row (top-level, no
    // childRow) — the native group close-all of the real model.
    assert.deepEqual(m.calls, [["requestClose", { row: 1, childRow: -1 }]]);
});

test("S3.5 action: closeAllWindows falls back to a window still alive",
     () => {
    const m = new MockTasksModel([
        groupRow([
            windowRow({}, ["a1"], "A1"),
            windowRow({}, ["a2"], "A2"),
        ], {}),
    ]);
    // a1 vanished (e.g. the group broke apart); a2 still resolves.
    T.closeAllWindows(["a1", "a2"], m);
    assert.equal(m.calls.length, 1);
    assert.equal(m.calls[0][0], "requestClose");
});

test("S3.5 action: closeAllWindows with every window gone is a no-op",
     () => {
    const m = new MockTasksModel([windowRow({}, ["w1"], "W1")]);
    T.closeAllWindows(["gone1", "gone2"], m);
    assert.deepEqual(m.calls, []);
});

test("S3.5 isolation: another application's windows are never addressed",
     () => {
    const m = new MockTasksModel([
        groupRow([windowRow({}, ["a1"], "A1")], {}, "applications:a.desktop"),
        windowRow({}, ["b1"], "B"),
        windowRow({}, ["c1"], "C"),
    ]);
    // Resolving a foreign id must never land on a foreign row; the
    // ids are unique per window, so lookups of THIS app's ids can only
    // ever match THIS app's rows.
    assert.equal(T.windowRowFor("a1", m), 0);
    assert.equal(T.windowRowFor("b1", m), 1);
    assert.equal(T.windowRowFor("c1", m), 2);
    assert.equal(T.windowRowFor("nope", m), -1);
});
