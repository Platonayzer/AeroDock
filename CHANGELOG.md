# Changelog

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
  (Manjaro, Plasma 6, 2026-11-26); structural regression checks added to
  `tests/validate.py` (now 58 checks).

### Not in P1 (by design, see specification § 3)

- Window management UI beyond activation (grouping, window lists, previews).
- Virtual desktop / activity filtering (P3).
- Magnification / parabolic animations (P4).
- Blur, shadows, visibility modes (P5).
