# Changelog

## S2 — Dock Geometry (2026-11-29)

### Added

- `panel/org.aerodock.panel/contents/ui/main.qml`: the S2 dock geometry —
  content-driven sizing (`Layout.preferredWidth` = row implicit width +
  internal margins; `fillWidth`/`fillHeight` deliberately unset so the
  shell `views/Panel.qml` forwards the preferred size into `panel.length`
  under `lengthMode=fit`), own rounded translucent background
  (`#1b1d24`, 78 %, radius 16) with the system panel background disabled
  via `Plasmoid.backgroundHints: NoBackground`, a temporary placeholder
  row (S2.3, count-configurable) standing in for the S3 task icons, and
  orientation-dependent sizing isolated in a single `verticalPanel`
  property.
- `tests/s2/`: geometry kit — `s2-configure-geometry.sh` (applies
  bottom/center/fit/floating/none to the existing AeroDock panel,
  selected by `type`, refuses ambiguous multiple instances, backs up the
  Plasma configs first via the S1 script), `s2-create-dock.sh` (new dock
  with the same defaults, refuses when one already exists),
  `s2-verify-config.sh` (runtime scripting evidence + persisted
  `[PlasmaViews][Panel N]` entries via kreadconfig6), `s2-eval.sh` and
  three JS scripts using only verified scripting-API string values
  (`"bottom"`, `"center"`, `"fit"`, `"none"` — confirmed against
  plasma-workspace 6.8.3 `shell/scripting/panel.cpp`).
- `S2_REPORT.md`: stage report — geometry model traced to the
  plasma-workspace/plasma-desktop sources, changed files, configuration
  semantics (existing instance / new installs / persistence), QML
  sizing without circular dependencies, runtime test matrix
  (`NOT TESTED` in dev, user procedure §15), performance notes and the
  `S2 BLOCKED` verdict pending target execution.

### Changed

- `tests/validate.py`: new S2 section S2-01…S2-08 (60 new checks, total
  now 238; post-acceptance fix of 2026-11-29 raised it to 241 — see
  the runtime-defect section): kit presence, QML geometry contract
  (explicit fillWidth/fillHeight false,
  NoBackground, no TaskManager/timers), verified scripting values,
  kit safety rules, config backups, dual-source verification, report
  contract.
- `.gitignore`: ignore `tests/s2/results/`.

### Unchanged

- `package/` (the P1 applet) — S2 touches only the panel containment
  and test infrastructure.


### S2 runtime fix (2026-11-29, post first acceptance)

First runtime acceptance showed the dock window spanning the whole screen
with the placeholder tiles clipped vertically and spread into equal giant
cells. Root causes (all verified against plasma-workspace/desktop sources):
(1) lengthMode=fit never became active — geometry could be applied before
the panel view existed and PanelView::restore() defaults to FillAvailable;
(2) the window thickness is owned by Plasma (scripting `height` /
[Defaults] thickness config) and the S2 kit never set it, so the 48px
content was clipped by the ~44px window; (3) the RowLayout stretched the
tiles across the full-width window. Fix: explicit `Layout.fillWidth:
false` / `Layout.fillHeight: false` in the containment QML (the stock
panel pattern), real content height in `Layout.preferredHeight`,
`p.height = 64` in both kit JS scripts, `thickness` read in
s2-verify-config.sh, and a reminder to re-apply geometry after the view
exists. Validator: 238 -> 241 checks.

### S2 adaptive tiles + kit versioning (2026-12-02, S2-KIT-V3)

Second acceptance round ("the tiles do not adapt to the panel size: a
thicker panel just covers them, a thinner one leaves them sticking
out") — the user had received a stale pre-fix kit (the downloadable
archives were not rebuilt), but the report exposed a real limitation
of the first fix: the tiles were a fixed 48px, so any other window
thickness clipped them or added dead margins. Fix: the placeholder
tile edge is now adaptive — `tileEdge = clamp(thickness -
2*internalMargin, 8, placeholderMaxSize=48)` computed from the current
containment size, so the tiles can never overflow the capsule; the
content row switched from an `anchors.fill` RowLayout (which spreads
extra width evenly across cells) to a centered `Row` that never
stretches its children; `Layout.preferredHeight` now reports the
fitting content (`tileEdge + 2*internalMargin`). Every kit file and
the panel QML carry a `S2-KIT-V3` version banner (s2-verify-config.sh
prints it first) so a stale kit is identifiable at a glance. Validator:
241 -> 252 checks (S2-02 adaptivity checks, new S2-09 banner checks).

## S1 — Runtime Validation Kit (2026-11-28)

### Added

- `tests/s1/`: runtime validation kit for the `org.aerodock.panel` Panel
  containment on the target Manjaro system — timestamped Plasma config
  backups (`s1-backup-config.sh`), environment capture
  (`s1-env-collect.sh`), installed-package verification
  (`s1-verify-package.sh`), panel enumeration/creation/removal through
  the `org.kde.PlasmaShell.evaluateScript` DBus scripting API
  (`s1-eval.sh`, `s1-list-panels.sh`, `s1-create-test-panel.sh`,
  `s1-remove-test-panel.sh`), an interactive Plasma Shell restart
  procedure with id-set comparison (`s1-restart-plasmashell.sh`) and
  journal log collection (`s1-collect-logs.sh`). Removal is guarded: it
  refuses anything whose containment is not `plugin=org.aerodock.panel`.
- `S1_REPORT.md`: stage report — environment separation, test matrix
  (runtime items honestly `USER CONFIRMATION`/`NOT TESTED`), evidence,
  the on-target procedure and the `S1 BLOCKED` verdict pending target
  execution.
- Structural checks S1-01…S1-08 in `tests/validate.py` (68 new checks,
  total now 178): kit presence, safe-by-construction script rules,
  verified scripting-API usage, no `CustomPanel` literal, report contract.

### Unchanged

- The `panel/org.aerodock.panel` package and all P1 files — S1 is a
  validation stage; no product changes were required.

## P1.1 — Dock View Extraction (2026-11-25)

### Added

- `package/contents/ui/DockView.qml`: the primary visual Dock interface
  (background, icon row, empty-state hint, per-icon context menu,
  launch handling) as a reusable component independent of the applet
  root. Inputs: `tasksModel` (required), `edgeLocation`, six appearance
  properties; output: `configureRequested()`. Prepared for hosting by
  a custom Plasma Panel containment in P2 (TD-010).
- `stages/P1.1-dock-view.md`: stage status, boundary description,
  verification state and limitations.
- Structural checks P1.1-01…P1.1-06 in `tests/validate.py` (27 new
  checks; total now 85): the component boundary (no `Plasmoid.*`
  access in DockView or its leaves, host wiring in `main.qml`) is now
  regression-guarded.

### Changed

- `package/contents/ui/main.qml` rewritten as the infrastructure host:
  it keeps the `TasksModel`, the pinning persistence sync and the panel
  `Layout` integration, and instantiates `DockView` passing data,
  configuration and the panel edge in; `configureRequested()` opens the
  widget dialog via `Plasmoid.internalAction("configure")`.
- `DockBackground.qml`, `DockIcon.qml`, `DockContextMenu.qml` take
  appearance/edge/configure as explicit properties instead of reading
  `Plasmoid.configuration` / `Plasmoid.location` / calling
  `Plasmoid.internalAction` themselves.

### Removed

- Dead code: `movePinned()` in `main.qml` had no callers (the context
  menu calls `tasksModel.move()` + `syncLaunchers()` directly).

### Not in P1.1 (by design)

- No new containment, no panel-integration changes, no new features;
  see `stages/P1.1-dock-view.md` for the boundary and `docs/
  technical-decisions.md` TD-010 for the rationale.

## P1 — Basic Dock (2026-11-24)

### Added

- Working dock UI: a horizontal, bottom-positioned, content-sized icon row
  inside a rounded translucent background
  (`package/contents/ui/main.qml`, `DockBackground.qml`).
- Pinned application icons rendered from a single `TasksModel`
  (`org.kde.taskmanager`): launcher rows stay visible even when the app is
  not running; a running app replaces its launcher row in place
  (`hideActivatedLaunchers`, `separateLaunchers`, `SortManual`).
- Application launching: left click activates/launches the app
  (`requestActivate`), middle click opens a new instance
  (`requestNewInstance`).
- Pin / unpin: context-menu entries using the verified launcher API
  (`requestAddLauncher` / `requestRemoveLauncher`).
- Reordering: "Move left/right" context-menu entries using `move()` +
  `syncLaunchers()` (reliable, minimal alternative to drag-and-drop in P1).
- Pinning persistence: the launcher list is stored in
  `Plasmoid.configuration.pinnedLaunchers` (StringList, group `Pinned`) and
  survives session restarts.
- Basic interaction: hover highlight, text tooltips with the application
  name (`PlasmaCore.ToolTipArea`), running indicator dot, startup spinner.
- Configuration dialog: icon size, icon spacing, background opacity, corner
  radius, theme mode (auto / light / dark / custom color)
  (`config.qml`, `ConfigGeneral.qml`).
- Structural validation for stage P1 in `tests/validate.py` (checks P1-01…P1-03),
  on top of the P0 suite.
- Documentation: `docs/technical-decisions.md`, `stages/P1-basic-dock.md`,
  refreshed `README.md`.

### Changed

- `package/contents/config/main.xml`: added `<kcfgfile name=""/>` (KDE
  convention, matches the upstream taskmanager schema); no key changes.
- `docs/02-architecture.md`: P1 sections updated to reflect what was
  actually implemented (reordering via menu instead of drag-and-drop).

### Fixed

- Context menu failed to instantiate at runtime ("Cannot assign to
  non-existent property onClosed", followed by "Type DockContextMenu
  unavailable" in `main.qml`): `PlasmaExtras.Menu` (libplasma `qmenu.h`)
  has no `closed` signal — the verified lifecycle API is the `status`
  property + `statusChanged` signal (`Status` enum:
  `Opening/Open/Closing/Closed`). The menu now destroys itself in
  `onStatusChanged` when `status === PlasmaExtras.Menu.Closed`, the same
  pattern as the upstream task manager. Found in the first on-target run
  (Manjaro, Plasma 6, 2026-11-25); structural regression checks added to
  `tests/validate.py` (now 58 checks).

### Not in P1 (by design, see specification § 3)

- Window management UI beyond activation (grouping, window lists, previews).
- Virtual desktop / activity filtering (P3).
- Magnification / parabolic animations (P4).
- Blur, shadows, visibility modes (P5).
