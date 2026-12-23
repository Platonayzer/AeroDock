# AeroDock — S3 Final Report (Application & Window Management)

**Scope:** the complete S3 development cycle — S3.0 through S3.6 —
closed out by the S3.6 integration, validation and performance stage.
**Date:** 2026-12-05 (S3.6 delivery) · 2026-12-07 (the on-target
campaign results integrated — § 10)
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

- **[STATIC]** — pinned by `tests/validate.py` (926 checks, all
  green; the structural/integration contract of the sources).
- **[AUTOMATED]** — proven by executable tests in a plain Linux
  environment (the S3.6 behavioral suite: the real dispatcher
  against a faithful mock of the verified model surface; 28/28).
- **[RUNTIME: OBSERVED]** — observed on the target machine by the
  project owner in the **2026-12-07 campaign**
  (`tests/s3.6/README.md`: I1–I15, G1–G4, P1–P6; raw record:
  `tests/s3.6/results/results.md`). The interactive matrix I2–I15
  was observed PASS; geometry G1, G2 (at 0/1/3 pins), G4 PASS;
  performance P1/P2/P3/P5 PASS and P4 partial (§ 9). Rows not
  executed are named as such (§ 11).
- **[RUNTIME: USER CONFIRMATION]** — still decidable only on the
  target machine: the one-command re-verification of the single
  § C.5 fix (restart + journal grep) and the optional gap-closers
  (the G3 thickness sweep, a second A→D cycle). No authoring
  environment of this project ever had a Plasma session — no
  runtime claim originates from them.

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
  [STATIC; RUNTIME: OBSERVED, rows I2–I3 (2026-12-07)].
- **Tiles render** the real themed icon (`decoration` role via
  `Kirigami.Icon`), a running dot, an active highlight, minimized
  dimming, an attention bar, a group count badge and a startup
  spinner (lazy `Loader`) [STATIC: S3.2-*; RUNTIME: OBSERVED —
  the indicators were observed against the real states in the
  2026-12-07 matrix (row I2); the s3.2 kit rows R1–R12 remain the
  per-feature procedure].
- **Click-driven updates only:** no duplicate launches from startup
  rows, no stale delegates after window close, model churn reflected
  in width via the unchanged `implicitWidth` chain [STATIC;
  RUNTIME: OBSERVED, rows I2, G2 (0/1/3 pins)].

## 3. Click and window behavior

The S3.3 dispatcher is a faithful port of the upstream task manager's
`TaskTools.js` click logic, plus the S3.5 window actions — the logic
now **[AUTOMATED: 28/28 behavioral scenarios]**, the wiring
**[STATIC: S3.3-*, S3.6-03]**, and the QML/Plasma behavior itself
**[RUNTIME: OBSERVED — s3.6 rows I3–I5, I11–I12 observed PASS in the
2026-12-07 campaign; the s3.3 kit rows R1–R15 are superseded by the
integrated matrix]**:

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
  [STATIC: S3.4-*; RUNTIME: OBSERVED, s3.6 I6 (2026-12-07)].
- **Reorder** is menu-driven (`Move earlier/later`, boundary-gated
  visibility): at action time the launcher position is re-read, the
  current row re-resolved, the destination validated as a pinned
  slot (client-side), then `move()` + `syncLaunchers()` — the model
  re-enforces the launcher-section barrier server-side. Running
  windows are never offered reordering; a running pinned app moves
  with its slot [STATIC: S3.4-04/05, S3.6-07; RUNTIME: OBSERVED,
  s3.6 I7–I8 (2026-12-07 — including order persistence).].
- No drag-and-drop, no wheel reordering — deliberately out of scope.

## 5. Context menus

- A single lazy `Component`: created per right click
  (`createObject` + `openRelative`), destroyed on
  `Status.Closed` — nothing menu-related exists between clicks, no
  delegate holds a menu, repeated open/close cannot accumulate
  [STATIC: S3.4-02, S3.6-06; RUNTIME: OBSERVED, s3.6 I14 + P5
  (2026-12-07)].
- The menu holds only identity values (launcher URLs, transient
  window ids) — never rows or model indexes. A model guard (the
  upstream Connections-as-property form) closes the menu on every
  structural model change, so a stale window list can never be
  offered [STATIC: S3.5-06/07, S3.6-06/07; RUNTIME: OBSERVED,
  s3.6 I10/I13 (2026-12-07)].
- Right-click opens no menu for startup rows and URL-less rows
  (documented behavior).

## 6. Grouped-window management

- The group menu lists every child window with distinguishable
  labels (live title, positional fallbacks for empty/duplicate
  titles, minimized marker), one activate and one close entry per
  window, gated per-window by `IsClosable` [STATIC: S3.5-*;
  RUNTIME: OBSERVED, s3.6 I4–I5 (2026-12-07)].
- `Close All Windows` issues ONE native `requestClose` on the group
  row — the model's own native close-all (forwarded to every child,
  a normal close; no process is ever terminated) — scoped strictly
  to the selected group; canceling the confirmation sends nothing
  [AUTOMATED for the resolution logic; RUNTIME: OBSERVED, s3.6 I9
  (2026-12-07) — Cancel closes nothing; only the group's windows].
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
  [STATIC: S3-06/07/08, S3.6-10; RUNTIME: OBSERVED — the seeding
  round-trip and row I8 (restart: same set, same order) were
  executed on the target 2026-12-07].

## 8. Geometry

The user-accepted S2 geometry is preserved end-to-end: independent
compact PanelView, horizontal centering, content-driven width
(`dockRow.implicitWidth → Layout.preferredWidth`, `fillWidth/
fillHeight` explicitly false), floating position with the dock's own
rounded translucent background (`NoBackground`), adaptive tiles
(`clamp(thickness − 2·margin, 8, 48)`) and the empty-state capsule.
S3 only changed the CONTENT of the row (model rows instead of a
fixed placeholder count) — verified by the S3.6 static regression
pins over the integrated sources [STATIC] and, with real content, by
the 2026-12-07 sweep: **G1 PASS, G4 PASS, G2 PASS at 0/1/3 pins**
(the 5+-pin point not evidenced); **G3 (the 48/64 thickness sweep)
NOT TESTED** in the campaign — the S2 acceptance (runtime-accepted
on this machine) stands, and no geometry code changed since. The
full S2 acceptance procedure was deliberately not repeated.

## 9. Performance characteristics

- **Measured on the target (2026-12-07; full table and caveats:
  S3.6_REPORT.md § D.1; raw samples `tests/s3.6/results/`):**
  dock idle with 3 pins — plasmashell **0.18 % CPU mean, 0.40 % max
  across 5 minutes**, the calmest measured state (no measurable
  dock-attributable idle delta — no hidden timer or binding loop);
  realistic content (6–8 windows) — **+1.38 MiB RSS mean** over the
  series (+12.3 MiB Rss / +11.3 MiB Pss end-snapshot ≈ 1.5 MiB per
  tile incl. shared icon caches), stable with no idle drift; the
  interaction burst — plasmashell 4.89 % mean / 21 % max **only
  while interacting** (last 30 s back at 0.87 %); the 10–20 menu
  cycles — RSS spread **1.04 MiB**, no growth. P4 partial (the
  dedicated 5-min post-interaction sample not taken; single cycle;
  no leak evidence — RSS flat through the whole burst). P6: zero
  AeroDock errors; ONE warning found and fixed (the TaskIcon
  accessibility literal — S3.6_REPORT.md § C.5), re-verification
  pending.
- **The static architecture audit is clean** (§ D of S3.6_REPORT.md):
  one model, no proxies, no timers/polling/intervals, two Connections
  total, no repeated config writes, menu cost zero while idle,
  one-shot scans only inside user actions, two opacity fades per
  tile + the startup-only spinner, no effects/shaders/network.

## 10. Tested environments

- **Authoring environments (all stages):** headless Linux containers
  (Python 3.12, Node 24 for S3.6) — static validation
  (926/926 checks green) and, since S3.6, executable behavioral tests
  of the dispatcher (28/28) plus `bash -n` on all 16 kit scripts.
  **No Plasma session ever ran there — no runtime claim of any kind
  originates from the project's own environments.**
- **Target environment — RUN (2026-12-07):** Manjaro Linux,
  **Plasma 6.7.5** (plasma-workspace/plasma-desktop/kwin/libplasma
  6.7.5-1), **Qt 6.11.2**, Wayland, kernel 6.12.112-1-MANJARO, 4
  CPU, ~12 GiB RAM — the project owner's machine, executing the
  s3.6 kit (static gate, install, seed, integration matrix, the
  geometry sweep as recorded, performance states A–C + the burst).
  Note: the plan's research baseline was Plasma 6.8/Qt 6.12 — the
  campaign ran on slightly older 6.7.5/6.11.2 and everything passed
  there; the API surface AeroDock uses is the stable set across
  these versions (plan § 7.3). Stage acceptance to date = the
  user's approvals of S0–S3.5 + the 2026-12-07 campaign.
- **Test inventory:** `tests/validate.py` (the static suite — P0
  through S3.6 sections); `tests/s3.6/tasktools-tests.mjs` (behavioral
  dispatcher tests); `tests/s1`, `tests/s2` (shell/JS kits for the
  target); `tests/s3.1`–`tests/s3.6` (the stage runtime kits; s3.1
  includes the guarded pin-list seeder/verifier scripts).

## 11. Unresolved limitations

1. **One pending re-verification:** rows I1/P6 (the zero-warnings
   journal gate) wait for the § C.5 fix's one-command re-run on the
   target (restart + grep — S3.6_REPORT.md § G.5). The fix is
   delivered; the interactive behavior was fully functional with the
   warning present.
2. **Measurement points not executed in the campaign:** G3 (the
   48/64 thickness sweep — the S2 acceptance stands, no geometry code
   changed since), G2's 5+-pin point, and P4's dedicated 5-minute
   post-interaction sample (single A→D cycle; no leak evidence —
   § 9). All close with the optional steps of S3.6_REPORT.md § G.5.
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
7. **Kit-script cosmetic warning** (deferred to S4 tooling): the
   accepted s1/s2/s3.1 scripts print a harmless `awk` regexp-escape
   warning (the `/^plugin\=/` patterns — S3.6_REPORT.md § I.3);
   seeding and verification were unaffected throughout the campaign.

---

*End of S3. The consolidated verdict — **S3 = PASSED WITH MINOR
ISSUES** (the 2026-12-07 on-target campaign integrated; the minor
issues are § 11.1–11.2 and the trade-offs of § 11.3–11.5, all
documented). The next stage (S4) starts only after explicit user
approval of this report and the one-command re-verification of
S3.6_REPORT.md § G.5.*
