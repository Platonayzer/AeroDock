# AeroDock — Technical Decisions (P1 / P1.1)

Implementation decisions for stages P1 and P1.1, continuing the P0
decision records in `docs/02-architecture.md` (ADR-001…ADR-007 remain
in force).

## TD-001 — One TasksModel for pinned and running apps

**Decision.** P1 uses a single `org.kde.taskmanager` `TasksModel` as the
dock model, exactly as ADR-002 planned. `LauncherTasksModel` was considered
for a "pinned-only" dock but is **not exported to QML** (verified: no
`QML_ELEMENT` in `libtaskmanager/launchertasksmodel.h`), so `TasksModel`
is the only supported QML entry point.

**Configuration** (all verified against `libtaskmanager/tasksmodel.h` and
`taskfilterproxymodel.cpp`):

| Property | Value | Why |
| --- | --- | --- |
| `sortMode` | `SortManual` | the user's pinned order must be preserved |
| `separateLaunchers` | `true` | pinned apps form a stable leading section |
| `hideActivatedLaunchers` | `true` | a running app's window task replaces its launcher row — one icon per app, at the pinned position |
| `groupMode` | `GroupDisabled` | grouped rows need the P2 window menu; without it every window is its own row |
| `filterByCurrentVirtualDesktop` / `filterByScreen` / `filterByActivity` | `false` | desktop filtering is stage P3 |

**Consequence for P1 scope.** Non-pinned running apps appear as separate
rows (no grouping yet). This is the documented P1 limitation; P2 adds
grouping + the window menu.

## TD-002 — Pinning persistence contract

**Decision.** `TasksModel.launcherList` is the runtime truth; the
configuration key `pinnedLaunchers` (StringList) is the persisted truth.
Sync is two-way and idempotent:

- `onLauncherListChanged` → write `Plasmoid.configuration.pinnedLaunchers`
  (fires on pin/unpin/reorder);
- `Component.onCompleted` → apply the stored list to the model;
- `Connections on Plasmoid.configuration.onPinnedLaunchersChanged` →
  re-apply if the config changed elsewhere (KConfigPropertyMap emits
  per-key `valueChanged`, verified in `kconfigpropertymap.cpp`).

This is the same pattern as the upstream taskmanager (`applets/taskmanager/
qml/main.qml`), where `setLauncherList` ignores equal values so the loop
terminates. Wayland window ids are never persisted (R-07): launcher URLs
are stable identifiers.

## TD-003 — Reordering via menu, not drag-and-drop

**Decision.** P1 ships "Move left / Move right" context-menu entries using
the verified `TasksModel.move(row, newPos)` + `syncLaunchers()` calls.
Drag-and-drop reordering was attempted in the plan but dropped: the
upstream implementation depends on `MouseHandler` + `DragHandler` +
`dragHelper` with `grabToImage`-based async drag images — a large surface
with known edge cases (the upstream code carries bug-fix comments about
async races). The spec allows deferring unreliable reordering ("if it can
be implemented reliably without compromising the core functionality").
DnD remains an option for P4 (interactions stage).

## TD-004 — In-panel representation, no popup

**Decision.** `main.qml` does not assign `fullRepresentation` /
`compactRepresentation`. Verified in `AppletQuickItem::init()`: when no
`fullRepresentation` is set, the children of the `PlasmoidItem` root are
the only representation and are placed directly in the panel — the same
pattern as the upstream taskmanager applet. This removes the popup
machinery entirely (the dock must always be visible in the panel).

## TD-005 — Background translucency without blur in P1

**Decision.** The dock background is a plain rounded `Rectangle` with
configurable opacity and theme-aware colors (auto / light / dark / custom).
Blur and shadows are deferred to P5 per risk R-03 (per-applet blur inside
a panel may need theme cooperation; the documented fallback is an opaque or
plain translucent background). No `ShaderEffect`, no `FastBlur`, keeping
P1 rendering cost minimal.

## TD-006 — No timers anywhere in the dock UI

**Decision.** The P1 UI contains zero `Timer` elements (enforced by test
P1-02). All updates flow from model signals; hover feedback is driven by
`TapHandler`/`containsMouse` and a short `Behavior on opacity`. This
implements the spec's "no unnecessary polling / no permanently running
timers" requirement and is checked structurally.

## TD-007 — `LauncherUrl` vs `LauncherUrlWithoutIcon` for pinning

**Decision.** Pin uses `LauncherUrl` (full URL, matches how the app was
resolved); unpin uses `LauncherUrlWithoutIcon` (the canonical form stored
in the launcher list, same asymmetry as the upstream context menu). URLs
are compared by the model after stripping the icon query string
(`launcherUrlsMatch`), so both forms resolve to the same launcher.

## TD-008 — Empty dock placeholder

**Decision.** When the model is empty the dock shows a short hint label
("AeroDock is empty…") instead of collapsing to zero width. This keeps the
widget grabbable in panel edit mode and tells the user how to add apps —
the alternative (invisible dock) fails discoverability.

## TD-009 — Context menu close lifecycle (PlasmaExtras.Menu Status API)

**Decision.** The context menu destroys itself in `onStatusChanged` when
`status === PlasmaExtras.Menu.Closed`.

**Rationale.** The first on-target run (Manjaro, Plasma 6, 2026-11-25)
failed with `Cannot assign to non-existent property "onClosed"`:
`PlasmaExtras.Menu` (libplasma
`src/declarativeimports/plasmaextracomponents/qmenu.h`, class
`QMenuProxy`) exposes the `status` property (`enum Status { Opening, Open,
Closing, Closed }`) with the `statusChanged` signal and **no** `closed`
signal. The upstream task manager (`plasma-desktop
applets/taskmanager/qml/ContextMenu.qml`) destroys its menu exactly this
way; the notifications applet (`EditContextMenu.qml`) forwards to a custom
`signal closed` from the same handler. Self-destruction on `Closed` keeps
the per-click creation in `main.qml`
(`contextMenuComponent.createObject(...)`) leak-free without changing the
creation pattern. Guarded structurally by two new checks in
`tests/validate.py`.

## TD-010 — DockView: a visual component independent of the applet root (P1.1)

**Decision.** The dock UI lives in `DockView.qml`, a plain `Item` whose
inputs are properties (`tasksModel` required; `edgeLocation`; six
appearance values defaulting to the KConfig XT schema) and whose only
output is the `configureRequested()` signal. `main.qml` remains the
infrastructure host: it owns the `TasksModel`, the pinning persistence,
and the panel `Layout` integration, and passes everything into DockView.
The leaf components (`DockBackground`, `DockIcon`, `DockContextMenu`)
take properties instead of reading `Plasmoid.configuration` /
`Plasmoid.location` / calling `Plasmoid.internalAction`.

**Rationale.** The long-term architecture is a custom Plasma Panel
containment (P2) that hosts the dock directly. Every `Plasmoid.*`
reference inside the visual tree is a dependency that would have to be
found and rewired at that point. Moving them to the host now is cheap
(the visual code is small and freshly verified); doing it later, with
grouping and window menus in the tree, would be a risky surgical edit.
The boundary is deliberately thin — properties, one model, one signal —
no framework, no abstraction layers ("avoid excessive abstraction").

**What DockView still depends on** (kept, they are UI-library deps, not
applet-root deps): Kirigami (`Units`, `Theme`, `Icon`), `PlasmaCore.
Types` + `ToolTipArea`, `PlasmaComponents3`, `PlasmaExtras.Menu`, and
`org.kde.taskmanager` roles/request methods on the model it is given.

**Regime.** `tests/validate.py` enforces the boundary structurally
(checks P1.1-01…P1.1-06): no `Plasmoid.*` token in DockView or its
leaves, host wiring present in `main.qml`. A future containment host
satisfies the same contract with its own model and config source.
