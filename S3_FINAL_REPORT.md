# AeroDock — S3 Final Report (Application & Window Management)

**Scope:** the complete S3 development cycle — S3.0 through S3.6 —
closed out by the S3.6 integration, validation and performance stage.
**Date:** 2026-12-05
**Product:** AeroDock, a KDE Plasma 6 native Panel-containment
floating dock (`org.aerodock.panel`, package
`panel/org.aerodock.panel/`), targeting Manjaro / Plasma 6 / Wayland,
built for low CPU/RAM and minimal architectural complexity.
**Purpose of this document:** a reliable handoff for the next
development stage (S4) — what exists, how it is built, what is
verified and HOW, and what is deliberately left open.

**Reading rule — the evidence status of every claim.** Throughout S3
the project enforced a strict separation between three kinds of
evidence, and this report keeps it:

- **[STATIC]** — pinned by `tests/validate.py` (924 checks, all
  green; the structural/integration contract of the sources).
- **[AUTOMATED]** — proven by executable tests in a plain Linux
  environment (the S3.6 behavioral suite: the real dispatcher
  against a faithful mock of the verified model surface; 28/28).
- **[RUNTIME: USER CONFIRMATION]** — decidable only on the target
  Manjaro/Plasma 6/Wayland machine through the delivered kits
  (`tests/s3.1`–`tests/s3.6`). **No authoring environment of this
  project ever had a Plasma session** — nothing below is claimed as
  runtime-confirmed BY THE PROJECT; the stage acceptances to date
  rest on the user's approvals of the stage reports, and the standing
  evidence procedures are the kits. The single consolidated deciding
  run for S3 as a whole is `tests/s3.6/README.md` (I1–I15, G1–G4,
  P1–P6).

---

## 1. Architecture

One QML Panel containment, one data source, zero custom plumbing:

- **Exactly one `TaskManager.TasksModel`** per panel instance, owned
  by the containment root in `main.qml` — configured entirely through
  its properties (no proxy models of our own, no per-delegate models,
  no C++ plugin, no background process, no network)
  [STATIC: S3-04, S3.6-02]. In Plasma 6.8 the TasksModel already
  contains the whole internal chain (launcher model, concatenation/
  filter/grouping proxies, the process-wide Wayland window tracking),
  so AeroDock adds nothing beside it.
- **Model configuration (the dock semantics):** `SortManual`,
  `separateLaunchers: true`, `launchInPlace: true`,
  `hideActivatedLaunchers: true`, `groupMode: GroupApplications`,
  `groupInline: false`, all screen/desktop/activity filters off —
  the same combination the upstream icons-only task manager uses
  [STATIC: S3-05].
- **The visual tree stays the S2 shape:** a plain centered `Row` +
  `Repeater` (deliberately no ListView), one stateless delegate
  (`TaskIcon.qml`, a pure leaf that never touches the model), the
  adaptive `tileEdge` sizing chain, the dock's own rounded background
  with the system background disabled [STATIC: S2-02, S3-10, S3.6-08].
- **Files:** `contents/ui/main.qml` (the host: model, persistence,
  delegate, input handlers, menu opener),
  `contents/ui/TaskIcon.qml` (the visual leaf),
  `contents/ui/TaskContextMenu.qml` (the lazy menu),
  `contents/code/TaskTools.js` (the ported upstream interaction
  dispatcher), `contents/config/main.xml` (the one-key KConfig XT
  schema). Old P1 applet package (`package/`) preserved untouched.
- **Everything is event-driven:** zero Timers, zero polling, zero
  intervals, zero periodic scans anywhere in the package
  [STATIC: S3.6-09]; the only model reads beyond declarative role
  bindings are one-shot, synchronous, click/menu-time only.

## 2. Application representation

- **Row semantics** (all through the model's own roles, never names or
  row order): a pinned, not-running app is a launcher row; a running
  app's window/group row occupies its pinned slot (`launchInPlace` +
  `hideActivatedLaunchers` — one tile per application, the P1-era
  correction); 2+ windows of one app collapse into one group-parent
  row; a launching app shows a transient startup row
  [STATIC + RUNTIME: USER CONFIRMATION, rows I2–I3].
- **Tiles render** the real themed icon (`decoration` role via
  `Kirigami.Icon`), a running dot, an active highlight, minimized
  dimming, an attention bar, a group count badge and a startup
  spinner (lazy `Loader`) [STATIC: S3.2-*; RUNTIME: USER
  CONFIRMATION, s3.2 rows R1–R12].
- **Click-driven updates only:** no duplicate launches from startup
  rows, no stale delegates after window close, model churn reflected
  in width via the unchanged `implicitWidth` chain [STATIC +
  RUNTIME: USER CONFIRMATION, rows I2, G2].

## 3. Click and window behavior

The S3.3 dispatcher is a faithful port of the upstream task manager's
`TaskTools.js` click logic, plus the S3.5 window actions — the logic
now **[AUTOMATED: 28/28 behavioral scenarios]** and the wiring
**[STATIC: S3.3-*, S3.6-03]**; the QML/Plasma behavior itself is
**[RUNTIME: USER CONFIRMATION, s3.3 rows R1–R15, s3.6 I3–I5, I11–I12]**:

- left click: launch a pinned launcher; raise an inactive window;
  minimize the active one; restore-then-activate a minimized one;
  cycle a group (most-recently-used first, wrap-around when a child
  is active, stacking-order fallback);
- middle click and Shift+left click: request a new instance;
- right click: the context menu only (button-separated handlers — a
  gesture can never trigger two paths);
- the menu's window actions: `Activate Window` (restore-first),
  `Close Window`, per-child `Activate/Close: <title>`, and
  `Close All Windows` behind a count+name confirmation submenu with
  an explicit Cancel;
- every action resolves its target synchronously at click time —
  indexes are derived through `makeModelIndex` and consumed in the
  same call; stale targets degrade to safe no-ops, never to an action
  on a different window [AUTOMATED].

## 4. Pinning and launcher ordering

- **Pin** (`requestAddLauncher`, the with-icon URL) and **unpin**
  (`requestRemoveLauncher`, the without-icon URL) go through the
  model's native launcher requests; duplicates are impossible by the
  model's own URL merging; unpinning never closes windows
  [STATIC: S3.4-*; RUNTIME: USER CONFIRMATION, s3.4 R1–R5, s3.6 I6].
- **Reorder** is menu-driven (`Move earlier/later`, boundary-gated
  visibility): at action time the launcher position is re-read, the
  current row re-resolved, the destination validated as a pinned
  slot (client-side), then `move()` + `syncLaunchers()` — the model
  re-enforces the launcher-section barrier server-side. Running
  windows are never offered reordering; a running pinned app moves
  with its slot [STATIC: S3.4-04/05, S3.6-07; RUNTIME: USER
  CONFIRMATION, s3.4 R6–R9, s3.6 I7].
- No drag-and-drop, no wheel reordering — deliberately out of scope.

## 5. Context menus

- A single lazy `Component`: created per right click
  (`createObject` + `openRelative`), destroyed on
  `Status.Closed` — nothing menu-related exists between clicks, no
  delegate holds a menu, repeated open/close cannot accumulate
  [STATIC: S3.4-02, S3.6-06; RUNTIME: USER CONFIRMATION, s3.4
  R14–R15, s3.6 I14 + P5].
- The menu holds only identity values (launcher URLs, transient
  window ids) — never rows or model indexes. A model guard (the
  upstream Connections-as-property form) closes the menu on every
  structural model change, so a stale window list can never be
  offered [STATIC: S3.5-06/07, S3.6-06/07; RUNTIME: USER
  CONFIRMATION, s3.5 R9–R11, s3.6 I10/I13].
- Right-click opens no menu for startup rows and URL-less rows
  (documented behavior).

## 6. Grouped-window management

- The group menu lists every child window with distinguishable
  labels (live title, positional fallbacks for empty/duplicate
  titles, minimized marker), one activate and one close entry per
  window, gated per-window by `IsClosable` [STATIC: S3.5-*;
  RUNTIME: USER CONFIRMATION, s3.5 R4–R6].
- `Close All Windows` issues ONE native `requestClose` on the group
  row — the model's own native close-all (forwarded to every child,
  a normal close; no process is ever terminated) — scoped strictly
  to the selected group; canceling the confirmation sends nothing
  [AUTOMATED for the resolution logic; RUNTIME: USER CONFIRMATION,
  s3.5 R7–R8, s3.6 I9].
- The upstream `GroupDialog`-style popup, previews, wheel cycling
  and audio indicators remain S4+.

## 7. Persistence

- Exactly one persisted key: `[Pinned] pinnedLaunchers` (StringList,
  KConfig XT, empty default) — the serialized form of
  `TasksModel.launcherList`; no window ids or other runtime state
  ever reach the configuration [STATIC: S3-02, S3.5-06].
- Two-way sync by exactly two handlers (one writer per direction,
  loop-free by the model's equal-value guard, event-proportional
  writes via the equal-value check + `writeConfig()`), and the
  startup order that applies the persisted list BEFORE attaching the
  view (no delegate churn, no empty-list overwrite of a valid list)
  [STATIC: S3-06/07/08, S3.6-10; RUNTIME: USER CONFIRMATION —
  session-restart persistence is kit row s3.1 R6 / s3.4 R10 / s3.6
  I8 and has NOT been executed by the project's environments].

## 8. Geometry

The user-accepted S2 geometry is preserved end-to-end: independent
compact PanelView, horizontal centering, content-driven width
(`dockRow.implicitWidth → Layout.preferredWidth`, `fillWidth/
fillHeight` explicitly false), floating position with the dock's own
rounded translucent background (`NoBackground`), adaptive tiles
(`clamp(thickness − 2·margin, 8, 48)`) and the empty-state capsule.
S3 only changed the CONTENT of the row (model rows instead of a
fixed placeholder count) — verified by the S3.6 static regression
pins over the integrated sources [STATIC]; the with-real-content
sweep is kit rows G1–G4 [RUNTIME: USER CONFIRMATION]. The full S2
acceptance procedure was deliberately not repeated.

## 9. Performance characteristics

- **No runtime CPU/RAM numbers exist** — no authoring environment
  had a Plasma session; no stage ever claimed a measurement. The
  S3.6 deliverable is the static audit plus the measurement
  procedure (`tests/s3.6/README.md` step 7, states A–D, `pidstat` +
  `smaps_rollup`, the defined interaction burst, rows P1–P6).
- **The static architecture audit is clean** (§ D of S3.6_REPORT.md):
  one model, no proxies, no timers/polling/intervals, two Connections
  total, no repeated config writes, menu cost zero while idle,
  one-shot scans only inside user actions, two opacity fades per
  tile + the startup-only spinner, no effects/shaders/network.
- **Acceptance expectations are pre-stated** (P1: no measurable
  idle-CPU delta — a persistent delta means a defect; P2: a small
  stable RSS/PSS delta for content; P4: no continuous memory growth;
  P5: no menu-object growth; P6: zero QML warnings).

## 10. Tested environments

- **Authoring environments (all stages):** headless Linux containers
  (Python 3.12, Node 24 for S3.6) — static validation
  (924/924 checks green) and, since S3.6, executable behavioral tests
  of the dispatcher (28/28) plus `bash -n` on all 16 kit scripts.
  **No Plasma session ever ran there — no runtime claim of any kind
  originates from the project's own environments.**
- **Target environment (the only runtime evidence source):** Manjaro
  Linux, KDE Plasma 6.8.x, Wayland, Qt 6.12 — the machine of the
  project's user, where the stage kits' procedures (s1–s2, s3.1–s3.6)
  are designed to run. Stage acceptance to date = the user's
  approvals of S0–S3.5; the consolidated S3 runtime decision
  (integration, geometry, performance) is the s3.6 kit, status: USER
  CONFIRMATION pending.
- **Test inventory:** `tests/validate.py` (the static suite — P0
  through S3.6 sections); `tests/s3.6/tasktools-tests.mjs` (behavioral
  dispatcher tests); `tests/s1`, `tests/s2` (shell/JS kits for the
  target); `tests/s3.1`–`tests/s3.6` (the stage runtime kits; s3.1
  includes the guarded pin-list seeder/verifier scripts).

## 11. Unresolved limitations

1. **The consolidated on-target run is outstanding** — every runtime
   row (stage kits + the S3.6 matrix) remains USER CONFIRMATION until
   `tests/s3.6/README.md` is executed on the target machine; the S3.6
   verdict (BLOCKED from the authoring environment) flips to PASSED
   with it.
2. **No runtime resource measurements** exist yet (procedure
   delivered; see § 9).
3. **Accepted behavioral trade-offs:** the menu closes on ANY
   structural model change (including unrelated apps); menu labels
   can go stale on non-structural changes; window titles are not
   elided; Close All resolves through the open-time id list.
4. **Hard-coded defaults** awaiting the S4 settings UI:
   minimize-on-active-click, middle-click = new instance, icon size,
   colors/margins.
5. **Deliberately deferred to S4+** (recorded in the plan § 14.8 and
   each stage's limitations): group popup/preview UX, wheel cycling,
   drag-and-drop, tooltips, audio indicators, per-activity pins,
   multi-screen behavior, X11, the visual design pass, settings UI.
6. **Process notes:** the S3.5 report's stale check count (713
   recorded vs. 731 actual — corrected in S3.6_REPORT.md § C); the
   plan's § 14/S3.6 deliverable list (tests/s3/, S3_REPORT.md,
   CHANGELOG refresh) was superseded by the S3.6 brief's deliverables
   (the S3.6 kit, the two closing reports) — the brief was treated as
   the authority; the CHANGELOG convention (stage record in reports +
   validator) was kept.

---

*End of S3. The next stage (S4) starts only after explicit user
approval of this report and the on-target run of
`tests/s3.6/README.md`.*
