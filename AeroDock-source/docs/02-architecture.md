# AeroDock — Architecture (P0)

Stage: **P0 — Research and Architecture**
Companion document: `01-research.md` (verified APIs), `03-verification-plan.md`.

---

## 1. System overview

AeroDock is a **pure-QML Plasma 6 applet** (no C++ in P0–P3 unless a
concrete limitation appears). It renders inside a Plasma panel and
delegates window tracking entirely to `libtaskmanager` — the same
library that powers the stock task manager. There is **no second
window-management system**, no background process, no polling: all data
flows from Qt model signals.

```
┌────────────────────────── Plasma Shell (plasmashell) ──────────────────────────┐
│                                                                                 │
│  Panel (containment; provides floating/centered look, auto-hide modes)          │
│  ┌───────────────────────────────────────────────────────────────────────────┐ │
│  │ AeroDock applet (PlasmoidItem root)                                       │ │
│  │                                                                           │ │
│  │  ui/main.qml            composition root, wires config → models → views   │ │
│  │  ├─ TaskDataProvider    wraps TaskManager.TasksModel + VirtualDesktopInfo │ │
│  │  │                      + ActivityInfo  (the ONLY TaskManager consumer)   │ │
│  │  ├─ DockBackground      KSvg/Rectangle translucent panel, radius, theme   │ │
│  │  ├─ DockLayout          Flow/Row adaptive container, spacing              │ │
│  │  ├─ DockIcon (Repeater) Kirigami.Icon + indicators + (P4) magnification   │ │
│  │  ├─ WindowMenu          per-task context menu (P2)                        │ │
│  │  └─ DockSettings        singleton-style typed access to Plasmoid config   │ │
│  │                                                                           │ │
│  │  contents/config/main.xml   KConfig XT schema (persistent settings)       │ │
│  └───────────────────────────────────────────────────────────────────────────┘ │
│                                                                                 │
│  libtaskmanager (org.kde.taskmanager QML module)                                │
│   ├─ TasksModel         windows+launchers, filtering, grouping, requests        │
│   ├─ VirtualDesktopInfo currentDesktop / desktopIds / names (signals)           │
│   └─ ActivityInfo       currentActivity / runningActivities (signals)           │
│                                                                                 │
│  KWin (Wayland) ← plasma-window-management protocol ← TasksModel backend        │
└─────────────────────────────────────────────────────────────────────────────────┘
```

## 2. Component responsibilities (target structure)

| Component | File (contents/ui/) | Responsibility | Stage |
| --- | --- | --- | --- |
| Composition root | `main.qml` | PlasmoidItem root; creates data layer, layout, background; binds `Plasmoid.configuration` | P0 (skeleton) → P1 |
| Data provider | `TaskDataProvider.qml` | Owns `TasksModel`, `VirtualDesktopInfo`, `ActivityInfo`; exposes typed/derived properties; **the single place that imports `org.kde.taskmanager`** (risk R1 isolation) | P1 |
| Dock background | `DockBackground.qml` | Translucent rounded background, corner radius, theme awareness (light/dark), optional KSvg panel SVG | P1/P5 |
| Dock layout | `DockLayout.qml` | Content-based width, spacing, adaptive wrap, ordering (pinned first) | P1/P5 |
| Dock icon | `DockIcon.qml` | Icon rendering, running/active indicators, click/hover, launch/activate, magnification hooks | P1/P4 |
| Window menu | `WindowMenu.qml` | Context menu: activate/close/minimize/maximize windows of a group, pin/unpin | P2 |
| Settings facade | `DockSettings.qml` | Defaults + units conversions on top of `Plasmoid.configuration` | P1/P5 |
| Config UI | `configGeneral.qml`, `configAppearance.qml`, … + `config/config.qml` | KCM tabs | P5 |

`src/` stays empty unless a stage proves a concrete need (see ADR-003).

## 3. Data flow

1. **Window events** (open/close/state/desktop/activity changes) arrive
   from KWin over the Wayland `plasma-window-management` protocol into
   libtaskmanager's `WaylandTasksModel`; `TasksModel` (a grouping proxy
   over launchers + windows + startups) emits fine-grained model signals.
2. **Desktop/Activity changes** arrive via `VirtualDesktopInfo.currentDesktopChanged`
   and `ActivityInfo.currentActivityChanged`.
3. `main.qml` binds `filterByCurrentVirtualDesktop` /
   `filterByActivity` to config; the model re-filters **in place** — no
   interface rebuild, no manual bookkeeping, no stale references
   (QModelIndex lifetime is managed by Qt).
4. Delegates (`DockIcon`) are created by a `Repeater`/`ListView` bound
   to the model; identity comes from `AppId`/`LauncherUrl`, window
   grouping from `IsGroupParent`/`ChildCount` — application identity and
   window identity stay separate by construction.

Pinned apps are launcher rows in the same `TasksModel`
(`IsLauncher`, `launcherList`), persisted via
`onLauncherListChanged → Plasmoid.configuration.launchers` — exactly the
upstream pattern, so pinning/ordering survive restarts.

## 4. Key mechanisms mapped to spec requirements

| Spec requirement | Mechanism (verified API) |
| --- | --- |
| Pinned apps visible when not running | `TasksModel` launcher rows (`IsLauncher`, `HasLauncher`) |
| Launch / activate / close / states | `requestNewInstance`, `requestActivate`, `requestClose`, `requestToggle*` |
| Grouping + multi-window | `groupMode`, `IsGroupParent`, `ChildCount`, `makeModelIndex(row, child)` |
| Current Desktop mode | `filterByCurrentVirtualDesktop: true` + `virtualDesktop` follows `VirtualDesktopInfo.currentDesktop` |
| All Desktops mode | filters off; `requestActivate` switches desktop automatically (KWin raises the window's desktop) |
| Windows on all desktops | `IsOnAllVirtualDesktops` role; model handles dedup |
| Desktops ≠ Activities | separate `VirtualDesktopInfo` vs `ActivityInfo` types + separate filter properties |
| Rapid desktop switching | model re-filter is O(visible rows); delegates are reused by QML engine; no timers |
| Config persistence | KConfig XT (`main.xml`) → `plasma-org.kde.plasma.desktop-appletsrc` |
| Visibility modes | delegated to host panel (ADR-005) |
| Multi-monitor | `filterByScreen` + `screenGeometry` (later stage) |
| Icons from theme | `Kirigami.Icon` with `decoration`/`LauncherUrl` |

## 5. Architecture Decision Records

### ADR-001: Pure-QML plasmoid inside a Plasma panel
**Decision.** AeroDock is a `Plasma/Applet` package, pure QML, placed by
the user into a (floating, centered, bottom) panel.
**Why.** Native integration, Wayland correctness, panel gives floating
look + auto-hide + multi-monitor geometry for free; no C++ → no ABI
issues, simplest possible distribution (`kpackagetool6 -i`).
**Trade-offs.** No custom window (no true "own dock window"); blur
limited to what the theme/panel background provides.

### ADR-002: Single TaskManager façade (TaskDataProvider.qml)
**Decision.** Only one component imports `org.kde.taskmanager`.
**Why.** Risk R1: the module is versioned 0.1 and not under the same
stability guarantee as Plasma Core. Isolating it makes an upstream API
shift a one-file patch.
**Consequence.** All consumers read derived properties
(`dockTasks`, `pinnedLaunchers`, `currentDesktopName`, …) or call
forwarded methods.

### ADR-003: No C++ unless a proven limitation requires it
**Decision.** `src/` remains empty through P1–P3. A C++ plugin is added
only for: (a) a feature impossible in QML with public APIs, or (b) a
measured performance need.
**Verification rule.** Each proposal must name the public API that is
missing and the measurement that shows the bottleneck.

### ADR-004: Event-driven only
**Decision.** No `Timer`, no polling, no loops. All updates come from
model/property signals. The only accepted animations are short,
user-interaction-driven (P4 magnification, hover).
**Why.** Spec §4 (performance is a product requirement); idle CPU must
stay at zero.

### ADR-005: Visibility modes delegated to the panel
**Decision.** Always visible / Auto-hide / Dodge ("intelligent") hide
are the host panel's modes; AeroDock documents this and does not
implement input interception.
**Why.** Verified in P0 research: those modes are containment features;
applet-level global mouse interception is not available on Wayland. This
is the spec-compliant "Wayland-compatible Plasma integration".

### ADR-006: Config keys land with their consumer
**Decision.** A `main.xml` entry is added in the same stage as the QML
that reads it (no speculative keys).
**Why.** Prevents dead settings and untested defaults; the P0 skeleton
already demonstrates the pattern with `desktopFilterMode`.

### ADR-007: Icon rendering and caching
**Decision.** `Kirigami.Icon` everywhere; the `LauncherUrlWithoutIcon`
role is preferred when only identity is needed (upstream speed
optimization). No custom pixmap caches.

### ADR-008: Testing strategy without a display server in CI
**Decision.** P0 ships `tests/validate.py` (structural checks: metadata
JSON validity, required keys, kcfg well-formedness, QML brace/paren
balance, forbidden-API lint). Interactive behavior is verified on the
target Manjaro machine per `03-verification-plan.md` checklists
(`plasmoidviewer`, `plasmashell --replace` sessions).
**Why.** The development sandbox has no Qt6/KDE toolchain (see research
§8 R5); claiming runtime tests here would be dishonest.

## 6. Stage plan (fits the 7-stage roadmap)

| Stage | Deliverable in architecture terms |
| --- | --- |
| P1 Basic Dock | `TaskDataProvider` + `DockLayout` + `DockIcon` + `DockBackground`; pinned launchers render, click launches, running indicator |
| P2 Window management | `WindowMenu`, grouping, activation, close/minimize/maximize, per-window list |
| P3 Virtual desktops & Activities | both desktop filter modes + activity filter + rapid-switch soak test |
| P4 Animations | three magnification modes on `DockIcon`, event-driven only |
| P5 Design & settings | full KCM (config.qml tabs), themes, sizes, spacing |
| P6 Optimization & release | measurements (RAM/CPU delta vs plasmashell baseline), packaging polish, docs |
