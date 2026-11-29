# AeroDock — P0: Architecture and Decision Records

Stage P0 deliverable. This document fixes the component structure, the
data flow, and the reasoning behind the load-bearing technical decisions.
It implements the architecture requirements of the project specification
(§ 2 Development Principles, § 5 Architecture) and consumes only the APIs
verified in `docs/01-research.md`.

## 1. System overview

AeroDock is a **pure QML Plasma 6 applet** that lives in a Plasma panel.
It renders a horizontal dock of application icons: pinned launchers plus
running window tasks, sourced from a single `TasksModel`. There is no
background process, no second window-management system, and no C++ code
in P0.

```
 Plasma panel (containment, provided by plasma-desktop)
 └── AeroDock applet (KPackage: Plasma/Applet, Id com.aerodock.plasma)
     └── contents/ui/main.qml  (PlasmoidItem root — infrastructure host)
         ├── TasksModel             [P1] single source of truth (ADR-002)
         │     pinning: launcherList (read/write) → config    [P1/P2]
         │     filters: filterByCurrentVirtualDesktop [P3]
         │              filterByActivity             [P3]
         │              filterByScreen               [P5]
         └── DockView.qml          [P1.1] the visual dock (no Plasmoid deps)
             ├── DockBackground.qml        [P1] rounded, translucent panel
             ├── icon row (Repeater)       [P1] delegates = DockIcon.qml
             │     model ── passed in by the host
             ├── DockContextMenu.qml       [P1] pin/unpin, move, configure
             └── config UI                 [P5] KConfig XT settings dialog
                  schema: contents/config/main.xml
 Virtual desktop events: VirtualDesktopInfo signals  [P3]
 Activity events:       ActivityInfo signals          [P3]
```

Stage annotations show when each component becomes real; everything in
P0 except the applet skeleton and the config schema is structure, not
code. Since P1.1 the visual dock (`DockView.qml`) is a self-contained
component the host feeds with a model, appearance values and an edge
location (TD-010) — the piece a custom Plasma Panel containment will
host in P2.

## 2. Component structure

The file layout below adapts the specification's suggested structure
(§ 5) to actual Plasma 6 packaging requirements — the widget code lives
under `package/contents/`, as required for a KPackage (see
`docs/01-research.md` § 2):

```
AeroDock/
├── CMakeLists.txt                 # plasma_install_package wrapper (no C++)
├── README.md
├── package/
│   ├── metadata.json              # KPlugin metadata; KPackageStructure Plasma/Applet
│   └── contents/
│       ├── ui/
│       │   ├── main.qml           # P1.1: PlasmoidItem host (model, pinning, Layout)
│       │   ├── DockView.qml       # P1.1: visual dock (reusable, Plasmoid-free)
│       │   ├── DockBackground.qml # P1 (parameterized in P1.1)
│       │   ├── DockIcon.qml       # P1 (parameterized in P1.1)
│       │   ├── DockContextMenu.qml# P1 (parameterized in P1.1)
│       │   └── config.qml         # P5: config dialog pages
│       └── config/main.xml        # P0: full KConfig XT schema (delivered)
├── src/                           # reserved: optional C++ (empty in P0)
├── tests/
│   └── validate.py                # P0: structural validation (delivered)
└── docs/
    ├── 01-research.md             # P0 (delivered)
    ├── 02-architecture.md         # this file (delivered)
    └── 03-verification-plan.md    # P0 (delivered)
```

`src/` exists only to reserve the name; per the specification, C++ is
introduced only if it solves a concrete technical limitation (ADR-004).

## 3. Data flow

**Window and application data.** A single `TasksModel` instance (P2) is
the only source of truth for running tasks. It is configured — never
re-implemented:

- desktop filtering: `filterByCurrentVirtualDesktop` follows desktop
  switches automatically (event-driven, satisfies spec § 2 "use
  event-driven architecture rather than polling");
- the "All Desktops" mode (spec § 3.3) simply disables that filter;
- grouping: `groupMode` + `groupingWindowTasksThreshold`, with
  `groupingAppIdBlacklist` for per-app exceptions;
- screen filtering (P5): `filterByScreen` + `screenGeometry`.

**Pinning.** Pinned applications are launcher tasks inside the same
model, driven by `launcherList` (read/write). The user-visible order is
`launcherList` order; it is persisted to `Plasmoid.configuration.
pinnedLaunchers` so pinning and ordering survive restarts (spec § 3.3
"Preserve application pinning and ordering"). `separateLaunchers` keeps
pinned icons in a stable leading section while still showing one row per
pinned app.

**Identity.** Applications are identified by `AppId` / `LauncherUrl`
(both stable across sessions); individual windows by model rows only.
This separation is required by spec § 3.1 and avoids the stale-reference
class of bugs: destroyed windows simply disappear from the model.

**Desktop switching.** `VirtualDesktopInfo` signals drive any UI state
that depends on the current desktop (e.g. an indicator); the task set
itself is re-filtered by the model. No component rebuilds on desktop
change (spec § 3.3 "Do not recreate the entire interface on every
desktop change").

## 4. Decision records

### ADR-001 — Pure QML implementation, no C++ in P0

**Decision.** The dock is implemented as a declarative QML plasmoid; no
C++ plugin is built.

**Rationale.** The specification forbids unnecessary C++ (§ 2, § 5); all
P1–P3 requirements (tasks, pinning, virtual desktops, activities) are
covered by the verified QML APIs (`TasksModel`, `VirtualDesktopInfo`,
`ActivityInfo`). A QML-only package also keeps installation user-level
and avoids ABI/compiler prerequisites.

**Revisit triggers.** Measured rendering cost of icon scaling in P4;
icon compositing requirements that cannot be met with model roles.

### ADR-002 — `TasksModel` is the single window-management source of truth

**Decision.** The dock never tracks windows itself; all window state
comes from one `TasksModel` configured through its properties.

**Rationale.** Spec § 3.2: "Avoid maintaining a second, inconsistent
window-management system." The model's signals are the event-driven
update path; row identity is owned by the model, so no stale references
can accumulate (spec § 7).

### ADR-003 — Virtual desktop filtering is model filtering, not UI logic

**Decision.** "Current Desktop" mode = `filterByCurrentVirtualDesktop:
true`; "All Desktops" mode = the same property `false`. No manual
re-computation of visible windows.

**Rationale.** The filter is implemented inside libtaskmanager against
the same window state the shell uses; handling windows-on-all-desktops
(`IsOnAllVirtualDesktops`) and rapid switching correctly in hand-written
logic is exactly the risk the specification calls out. Desktop ids on
Wayland are strings (see `docs/01-research.md` § 5.4) and are never
persisted by AeroDock.

### ADR-004 — C++ is an escalation, not a foundation

**Decision.** `src/` stays empty until a verified limitation demands C++.

**Rationale.** Spec § 5: "Do not introduce C++ unless it solves a
concrete technical limitation." Any future C++ must come with a
documented limitation number and a removal plan if upstream closes the
gap.

### ADR-005 — The dock lives in a Plasma panel

**Decision.** AeroDock is a panel applet (not a standalone window, not
a custom containment).

**Rationale.** On Wayland, application windows cannot position or
layer themselves (spec § 3.7 forbids relying on unsupported global
interception). Panel placement gives the dock free multi-monitor
placement (a panel exists per screen), correct struts handling and the
panel's own auto-hide mechanisms. Consequences are documented as R-04
(visibility modes map to panel settings) and R-06 (monitor choice =
where the user puts the panel) in `docs/01-research.md` § 9.

### ADR-006 — Pinning persists in widget configuration

**Decision.** The pinned list is stored as `pinnedLaunchers`
(StringList, group `Pinned`) in the KConfig XT schema and applied to
`TasksModel.launcherList` on load.

**Rationale.** Configuration persistence across sessions and plasmashell
restarts is a Plasma-provided property of KConfig XT applets (spec § 6);
storing launcher URLs (not window ids) keeps identity stable across
reboots (see R-07 in the research doc).

### ADR-007 — Staged delivery with per-stage acceptance

**Decision.** Features land in the fixed stages P0–P6 defined by the
specification (§ 9); each stage must pass its acceptance matrix
(`docs/03-verification-plan.md`) before the next one starts.

**Rationale.** Spec § 9: each stage produces a working or independently
verifiable deliverable; unresolved dependencies may not be skipped.

## 5. Performance plan (implements spec § 4)

- **Event-driven updates:** model signals only; no timers, no polling
  (verified filter properties make this possible, ADR-003).
- **Minimal object creation:** a `ListView` with delegates for icons;
  no per-window item is created outside the delegate lifecycle.
- **Icon caching:** icons come from the model's `decoration` role and
  the icon theme; no custom icon loading in QML.
- **Lazy loading:** config UI and context menus are created on demand.
- **Animations:** short, optional, event-triggered (hover/enter), three
  user-selectable modes (none / subtle / parabolic) with a duration cap
  (schema: `animationMode`, `animationDuration`).
- **Measurement discipline:** per spec § 4, no RAM/CPU numbers are
  claimed until P6; P6 measures the *incremental* cost of the dock
  relative to the plasmashell baseline (protocol in
  `docs/03-verification-plan.md` § 9).

## 6. Reliability plan (implements spec § 7)

| Spec scenario | Mechanism |
| --- | --- |
| Window open/close/terminate | model rows inserted/removed automatically (ADR-002) |
| Rapid desktop switching | model re-filter (ADR-003); UI never rebuilt |
| Multiple windows per app | `groupMode` grouping + `WindowMenu.qml` |
| Windows on all desktops | `IsOnAllVirtualDesktops` handled by the model filter |
| Moving windows between desktops | model updates; no AeroDock state to invalidate |
| plasmashell restart | widget reload from config (ADR-006) |
| Theme changes | Plasma-styled components re-style automatically |
| Screen resolution / monitor changes | containment-driven; `screenGeometry` rebinds |
| Runtime configuration changes | KConfig XT values update bindings live |

## 7. P0 scope summary

Delivered in P0 (this repository state):

1. `docs/01-research.md` — verified API inventory with follow-ups.
2. `docs/02-architecture.md` — this document.
3. `docs/03-verification-plan.md` — per-stage acceptance matrix.
4. `package/` — installable, loadable applet skeleton: metadata.json,
   `main.qml` (PlasmoidItem root, config plumbing proof), full KConfig
   XT schema.
5. `tests/validate.py` — structural validation, wired into CI.

Not in P0 (deferred by design): all dock features P1–P6.
