# AeroDock — P0: Verified API Research

Stage P0 deliverable. Every API listed here was checked against upstream
KDE sources on **2026-11-24**. Nothing in this document is invented: each
section states what was verified and in which source. Items that could not
be fully verified are explicitly marked **UNVERIFIED** and carry a
follow-up task in section 9.

Per the project specification: no fabricated API calls, no deprecated
Plasma 5 interfaces, no unsupported X11 assumptions.

## 1. Verification method

Three kinds of sources were used:

1. **Official developer documentation** — the KDE Plasma widget guides on
   develop.kde.org (plasmoid API, metadata rules, canonical examples).
2. **Upstream source code** — `libplasma` (package type, install macro,
   bundled example applets) and `plasma-workspace` / `libtaskmanager`
   (TasksModel, VirtualDesktopInfo, ActivityInfo, roles, request methods),
   read from the official KDE repositories on invent.kde.org and their
   GitHub mirrors (github.com/KDE/libplasma, github.com/KDE/plasma-workspace).
3. **Canonical example applets** — the `examples/applets/*` tree shipped in
   libplasma (helloworld, configuration), which compile against Plasma 6.

| Source | Verified in this document |
| --- | --- |
| https://develop.kde.org/docs/plasma/widget/porting_kf6 | `PlasmoidItem` API, metadata.json rules for Plasma 6, unversioned imports |
| https://develop.kde.org/docs/plasma/widget/setup | canonical minimal `main.qml` examples, KPackage structure notes |
| https://invent.kde.org/plasma/libplasma (`PlasmaMacros.cmake`, `examples/applets/`) | `plasma_install_package` signature and examples |
| https://invent.kde.org/plasma/plasma-workspace (`libtaskmanager/*.h`) | `TasksModel` properties, task roles, request methods, `VirtualDesktopInfo`, `ActivityInfo`, module provenance |
| https://invent.kde.org/plasma/libplasma (`src/declarativeimports/plasmaextracomponents/qmenu.h`) | `PlasmaExtras.Menu` / `MenuItem` API: status + statusChanged, placement, open/openRelative (section 4.4) |
| https://invent.kde.org/plasma/plasma-desktop (`applets/taskmanager/qml/`) | upstream task manager applet patterns: menu lifecycle, `makeModelIndex`, `data()` |

## 2. Packaging: the Plasma/Applet package

A Plasma 6 widget is a KPackage of structure `Plasma/Applet` with the
following layout (entry point is always `contents/ui/main.qml`):

```
package/
├── metadata.json                 # required JSON metadata (Plasma 6)
└── contents/
    ├── ui/main.qml               # entry point
    └── config/main.xml           # KConfig XT schema (optional)
```

Rules for `metadata.json` in Plasma 6, verified against the porting guide
and the libplasma examples:

- All plasmoids must use JSON metadata (`metadata.json`).
- The package type is declared at the **top level**:

  ```json
  "KPackageStructure": "Plasma/Applet"
  ```

  This replaces the old `KPlugin.ServiceTypes: ["Plasma/Applet"]` key,
  which must not be present.
- `"X-Plasma-API-Minimum-Version": "6.0"` is **required**: plasmoids
  without this key are assumed to be Plasma 5-only and are not offered in
  the widget UI.
- `X-Plasma-MainScript` must be **removed** — `ui/main.qml` is always the
  entry point.
- `X-Plasma-API` must be **removed**.
- The `KPlugin` section carries the plugin identity: `Id`, `Name`,
  `Description`, `Version`, `Category`, `License`, `Authors`,
  `EnabledByDefault`, `Icon`, `Website`.

The project's `package/metadata.json` follows all of the above; its
`KPlugin.Id` is `com.aerodock.plasma`, read by `CMakeLists.txt` to derive
the install directory.

## 3. Build and installation

### 3.1 CMake

`plasma_install_package` is provided by KF6 `Plasma` (libplasma,
`PlasmaMacros.cmake`), after `find_package(Plasma REQUIRED)`. The
verified signature is:

```cmake
plasma_install_package(path componentname [root] [type])
```

Examples verified in libplasma's own build files:

```cmake
plasma_install_package(bugreport org.kde.example.bugreport)      # applet (2-arg form)
plasma_install_package(package org.kde.plasma.%{APPNAMELC} wallpapers wallpaper)
```

AeroDock uses the two-argument applet form, which relies on the
`KPackageStructure` key inside `metadata.json`:

```cmake
plasma_install_package(package ${PLUGIN_ID})
```

The project is pure QML, so `project(... LANGUAGES NONE)` is sufficient;
no C++ compiler is required to build in P0.

### 3.2 Build, install, test, uninstall

Verified tooling (from README and KDE documentation):

```bash
# CMake user-level install
cmake -B build -DCMAKE_INSTALL_PREFIX=~/.local -DBUILD_TESTING=OFF
cmake --build build
cmake --install build

# Package tool only (no CMake)
kpackagetool6 -t Plasma/Applet -i package
kpackagetool6 -t Plasma/Applet -r com.aerodock.plasma   # uninstall

# Standalone testing without touching the session
plasmoidviewer -a com.aerodock.plasma      # from plasma-sdk
plasmawindowed com.aerodock.plasma
```

## 4. QML runtime: the plasmoid API

### 4.1 Root element: `PlasmoidItem`

`PlasmoidItem` (module `org.kde.plasma.plasmoid`, imported **without a
version number** — versioned imports are deprecated in Qt 6 and can cause
bugs) is the mandatory root element for Plasma 6 applets. Verified
properties:

| Property | Meaning |
| --- | --- |
| `compactRepresentation` | item shown when the applet is collapsed (e.g. icon in a panel) |
| `fullRepresentation` | item shown when expanded / in a popup |
| `preferredRepresentation` | which of the two to prefer when space allows |
| `switchWidth`, `switchHeight` | size thresholds for auto-switching |
| `activationTogglesExpanded` | whether activating the applet toggles the popup |
| `toolTipMainText`, `toolTipSubText`, `toolTipTextFormat`, `toolTipItem` | tooltip content |
| `hideOnWindowDeactivate` | hide the popup when it loses focus |
| `plasmoid` | back-pointer to the `Applet` instance (new in Plasma 6) |

Representations are assigned **directly as items** (no `Component`
wrapper). Verified pattern from the libplasma `config` example:

```qml
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasmoid
import org.kde.plasma.components as PlasmaComponents

PlasmoidItem {
    fullRepresentation: ColumnLayout {
        PlasmaComponents.Label { text: i18n("Hello world") }
    }
}
```

If `compactRepresentation` is not set, the framework shows a default
compact representation built around the applet icon from `metadata.json`.

### 4.2 The `Plasmoid` attached property

Read/write access to applet-level state: `Plasmoid.configuration.<key>`
(KConfig XT values), `Plasmoid.title`, `Plasmoid.icon`. Verified usage
from the libplasma `config` example:

```qml
checked: Plasmoid.configuration.BoolTest
onToggled: Plasmoid.configuration.BoolTest = checked
```

Configuration values persist automatically (Plasma stores them per widget
instance; they survive session and plasmashell restarts).

### 4.3 UI components and metrics

Verified from the canonical examples:

- `org.kde.plasma.components as PlasmaComponents` — `Label`, `CheckBox`,
  `TextField`, `SpinBox` (Plasma-styled controls).
- `org.kde.kirigami as Kirigami` — `Kirigami.Units.gridUnit`,
  `Kirigami.Units.smallSpacing`, `Kirigami.Units.largeSpacing` (metrics).
- `i18n()` for translated user-visible strings (required by KDE policy).

### 4.4 Context menus: `PlasmaExtras.Menu`

The applet context menu uses `Menu` from `org.kde.plasma.extras` (libplasma
`src/declarativeimports/plasmaextracomponents/qmenu.h`, class `QMenuProxy`).
Verified API surface:

| Member | Kind | Notes |
| --- | --- | --- |
| `content` | default property | list of `PlasmaExtras.MenuItem` |
| `visualParent` | property | item the menu is positioned against |
| `placement` | property | `PopupPlacement` enum (e.g. `TopPosedLeftAlignedPopup`) |
| `status` | property | `Status` enum: `Opening`, `Open`, `Closing`, `Closed` |
| `statusChanged` | signal | the lifecycle signal — there is **no** `closed` signal |
| `open(x, y)`, `openRelative()`, `close()` | invokables | open at coordinates / relative to `visualParent` |
| `triggered(item)`, `triggeredIndex(index)` | signals | item activation |
| `clearMenuItems()`, `addMenuItem(...)`, `addSection(text)`, `removeMenuItem(item)` | invokables | dynamic content |

`PlasmaExtras.MenuItem` (same header, confirmed in upstream usage): `text`,
`icon`, `enabled`, `visible`, `checkable`, `checked`, `separator`,
`section`, `action`, `onClicked`.

Usage pattern — identical to the upstream task manager
(`plasma-desktop/applets/taskmanager/qml/ContextMenu.qml`, created per
click from a `Component` and destroyed when closed):

```qml
PlasmaExtras.Menu {
    onStatusChanged: {
        if (status === PlasmaExtras.Menu.Closed) {
            menu.destroy();
        }
    }
}
```

This section was added after the first on-target run (2026-11-25)
initially failed with `Cannot assign to non-existent property
"onClosed"`; the notifications applet (`EditContextMenu.qml`) confirms
the same `onStatusChanged` + `Status.Closed` idiom.

## 5. Task management: `org.kde.taskmanager`

### 5.1 Provenance and import

The QML module is built by **plasma-workspace**, not plasma-desktop.
Verified in `plasma-workspace/libtaskmanager/CMakeLists.txt`:

```cmake
ecm_add_qml_module(taskmanager
    URI "org.kde.taskmanager"
    VERSION 0.1
    GENERATE_PLUGIN_SOURCE
    ...
)
```

> **Correction to an earlier draft:** the README of this repository
> attributed `org.kde.taskmanager` to `plasma-desktop`. The module is
> provided by **plasma-workspace** (`libtaskmanager`); `plasma-desktop`
> is still required as the source of the panel and desktop containments
> that host the widget. On a default Plasma installation both packages
> are present. The README has been updated.

Import (versioned as registered upstream):

```qml
import org.kde.taskmanager 0.1 as TaskManager
```

### 5.2 `TasksModel` — verified properties

`TasksModel` combines window tasks, launcher (pinned) tasks and startup
tasks into one list model with filtering, sorting and grouping.

**Counting and pinning:**

| Property | Type | Meaning |
| --- | --- | --- |
| `count` | int | row count |
| `launcherCount` | int | number of pinned launchers |
| `launcherList` | QStringList | pinned launcher URLs — **read/write**, this is the pinning API |
| `anyTaskDemandsAttention` | bool | any task demanding attention |

**Filtering (all read/write):**

| Property | Type | Meaning |
| --- | --- | --- |
| `virtualDesktop` | QVariant | the virtual desktop to filter by |
| `filterByVirtualDesktop` | bool | enable desktop filtering |
| `filterByCurrentVirtualDesktop` | bool | filter by the *current* desktop (follows desktop switches automatically) |
| `screenGeometry` | QRect | the screen to filter by |
| `filterByScreen` | bool | enable screen filtering |
| `regionGeometry` | QRect | region filter anchor |
| `filterByRegion` | RegionFilterMode | region filter mode |
| `activity` | QString | the activity to filter by |
| `filterByActivity` | bool | enable activity filtering |
| `filterMinimized`, `filterNotMinimized`, `filterNotMaximized`, `filterHidden` | bool | window-state filters |

**Sorting and grouping:**

| Property | Type | Meaning |
| --- | --- | --- |
| `sortMode` | SortMode | sorting strategy (enum; see section 9, R-01) |
| `separateLaunchers` | bool | keep pinned launchers in a leading section |
| `launchInPlace` | bool | click-to-launch without hiding launcher |
| `hideActivatedLaunchers` | bool | hide launchers that become running tasks |
| `groupMode` | GroupMode | grouping strategy; verified values: `GroupDisabled`, `GroupApplications` |
| `groupInline` | bool | inline child tasks into the parent row |
| `groupingWindowTasksThreshold` | int | only group when window count exceeds this |
| `groupingAppIdBlacklist`, `groupingLauncherUrlBlacklist` | QStringList | per-app grouping exceptions |
| `taskReorderingEnabled` | bool | allow task reordering |
| `activeTask` | QModelIndex | the currently active task |

### 5.3 Roles (model data)

`display` and `decoration` come from the Qt base roles (window/app title
and icon). The additional roles are declared in
`AbstractTasksModel::AdditionalRoles` (verified):

| Role | Meaning |
| --- | --- |
| `AppId` | KService desktopEntryName (`.desktop` name sans extension) |
| `AppName`, `GenericName` | application names |
| `LauncherUrl`, `LauncherUrlWithoutIcon` | URL used to launch the app |
| `WinIdList` | window ids — on Wayland only meaningful in-process, on X11 global |
| `IsWindow`, `IsStartup`, `IsLauncher`, `HasLauncher` | task kind |
| `IsGroupParent`, `ChildCount`, `IsGroupable` | grouping state |
| `IsActive` | the currently active task |
| `IsClosable`, `IsMovable`, `IsResizable`, `IsMaximizable`, `IsMinimizable` | available actions |
| `IsMaximized`, `IsMinimized`, `IsKeepAbove`, `IsKeepBelow`, `IsFullScreen` | window state |
| `IsFullScreenable`, `IsVirtualDesktopsChangeable` | available state toggles |
| `VirtualDesktops`, `IsOnAllVirtualDesktops` | desktop membership |
| `Geometry`, `ScreenGeometry` | window and screen geometry |
| `Activities` | activity membership |
| `IsDemandingAttention` | attention requests |
| `SkipTaskbar`, `SkipPager` | WM hints |
| `AppPid` | process id, best-effort — **must not** be used for destructive actions |
| `StackingOrder`, `LastActivated` | ordering metadata |
| `ApplicationMenuServiceName`, `ApplicationMenuObjectPath` | app menu DBus addresses |
| `IsHidden` | window hidden on screen (≠ minimized) |
| `CanLaunchNewInstance` | new-instance launch possible |
| `HasNoBorder`, `CanSetNoBorder` | no-border state (Plasma ≥ 6.4) |
| `IsExcludedFromCapture` | hidden from screencasts (Plasma ≥ 6.6) |
| `StorageId`, `IsMapped` | service storage id, mapped state (Plasma ≥ 6.8) |

### 5.4 Actions on tasks (QML-invokable, verified)

All are methods on the model, taking a model index:

- `requestActivate(index)` — launch (launcher task) or raise/focus
  (window task).
- `requestNewInstance(index)` — open a new instance of the app.
- `requestOpenUrls(index, urls)` — open URLs with the app.
- `requestClose(index)` — close the window.
- `requestMove(index)`, `requestResize(index)` — interactive move/resize.
- `requestToggleMinimized(index)`, `requestToggleMaximized(index)`,
  `requestToggleFullScreen(index)`, `requestToggleKeepAbove(index)`,
  `requestToggleKeepBelow(index)` — state toggles.
- `requestVirtualDesktops(index, desktops)` — move a window to desktops
  (leaving others). **Empty list means "all desktops"**; on Wayland ids
  are strings, on X11 they are `uint > 0` (and only the first entry is
  used there).
- `requestNewVirtualDesktop(index)` — move to a newly created desktop.
- `requestActivities(index, activities)` — set activity membership.
- `requestPublishDelegateGeometry(index, delegate)` — inform the WM about
  the visual delegate's geometry (needed for e.g. the grouping popup /
  smart placement).
- `requestSendToOutput(index, screen)` — move to another output
  (Plasma ≥ 6.9).

## 6. Virtual desktops: `VirtualDesktopInfo`

Verified complete QML surface (`libtaskmanager/virtualdesktopinfo.h`):

**Properties:** `currentDesktop` (QVariant), `numberOfDesktops` (int),
`desktopIds` (QVariantList), `desktopNames` (QStringList),
`desktopLayoutRows` (int), `navigationWrappingAround` (bool).

**Signals:** `currentDesktopChanged`,
`currentDesktopForScreenChanged(screenName)`, `numberOfDesktopsChanged`,
`desktopIdsChanged`, `desktopNamesChanged`, `desktopPositionsChanged`,
`desktopLayoutRowsChanged`, `navigationWrappingAroundChanged`.

**Invokables / methods:** `currentDesktopByScreenName(screenName)`,
`currentDesktopByScreenGeometry(rect)`, `position(desktop)`,
`requestActivate(desktop)`, `requestActivateOnScreen(desktop, screenName)`,
`requestCreateDesktop(position)`, `requestRemoveDesktop(position)`.

Combined with `TasksModel.filterByCurrentVirtualDesktop`, this gives the
event-driven "Current Desktop" mode required by the specification: the
model re-filters itself when the desktop changes, without polling and
without rebuilding the UI.

## 7. Activities: `ActivityInfo`

Verified QML surface (`libtaskmanager/activityinfo.h`):

**Properties:** `currentActivity` (QString), `numberOfRunningActivities`
(int).

**Signals:** `currentActivityChanged`,
`numberOfRunningActivitiesChanged`, `namesOfRunningActivitiesChanged`.

**Invokables:** `runningActivities()`, `activityName(id)`,
`activityIcon(id)`.

**Risk (documented limitation):** the class header describes itself as a
wrapper that is "a placeholder, to be moved into KActivities". It is the
public API consumed by Plasma's own task manager, but its long-term home
may change. Fallback plan (spec § 3.4): if `ActivityInfo` becomes
unusable, `TasksModel.filterByActivity` can be disabled
(`activitiesIntegration = false`) with no other behavior change.

## 8. Configuration: KConfig XT

Verified schema format (`contents/config/main.xml`):

- root element `<kcfg>` in the namespace
  `http://www.kde.org/standards/kcfg/1.0`;
- `<group name="...">` sections containing `<entry>` elements;
- each `<entry>` has `name` and `type` (`Int`, `Bool`, `String`,
  `StringList`, `Color`, ...) plus `<label>`, `<default>`, `<min>`,
  `<max>` children;
- values are exposed to QML as `Plasmoid.configuration.<name>` and are
  persisted by Plasma per widget instance.

AeroDock's full schema (all keys from specification § 6) ships in P0; see
`package/contents/config/main.xml`.

## 9. Risks and follow-ups

| ID | Risk | Disposition |
| --- | --- | --- |
| R-01 | Exact `SortMode` enum values were not yet extracted from `tasksmodel.h`. | Confirm in P1 before first use; default to "no sorting" behavior available without the enum by leaving `sortMode` unset. |
| R-02 | Grouped-task UI (group parent rows, child delegates) has UX subtleties. | Read Plasma's own task manager applet before designing P2 delegates. |
| R-03 | Translucent dock background with blur **inside a panel applet**: panels draw their own background; per-applet blur may need theme-level cooperation. | P5: prototype; documented fallback is an opaque/solid background. |
| R-04 | Auto-hide is a **panel** (containment) property; applets have no API to hide the panel. | Visibility setting will map to user guidance / panel config in P5; the dock itself always renders when its panel is visible. |
| R-05 | `ActivityInfo` is nominally a placeholder for a future KActivities class. | Safe fallback documented in section 7. |
| R-06 | Multi-monitor: the applet runs inside a panel that already belongs to one screen; `filterByScreen` + `screenGeometry` cover window filtering. | P3/P5: monitor selection primarily decides *where the user places the panel*; geometry recalculation follows the containment. |
| R-07 | Wayland window ids (`WinIdList`) are only meaningful in-process. | Never store or compare window ids across sessions; use `AppId` / `LauncherUrl` as stable identities (P2 grouping rules). |

## 10. Verification log

| Date | Item | Result |
| --- | --- | --- |
| 2026-11-24 | `PlasmoidItem` property list and direct-item representations | verified — develop.kde.org porting guide + libplasma examples |
| 2026-11-24 | metadata.json rules (KPackageStructure, Minimum-Version 6.0, no MainScript/API/ServiceTypes) | verified — develop.kde.org porting guide + setup guide |
| 2026-11-24 | `plasma_install_package(path componentname [root] [type])` | verified — libplasma `PlasmaMacros.cmake` and example CMakeLists |
| 2026-11-24 | `org.kde.taskmanager` URI 0.1, built by plasma-workspace | verified — `libtaskmanager/CMakeLists.txt` |
| 2026-11-24 | `TasksModel` Q_PROPERTY list, `GroupMode` values `GroupDisabled`/`GroupApplications` | verified — `tasksmodel.h`, `taskgroupingproxymodel.cpp` |
| 2026-11-24 | `AbstractTasksModel::AdditionalRoles` list and all `request*` methods | verified — `abstracttasksmodel.h` |
| 2026-11-24 | Wayland/X11 virtual desktop id semantics | verified — `requestVirtualDesktops` docstring |
| 2026-11-24 | `VirtualDesktopInfo` full API | verified — `virtualdesktopinfo.h` |
| 2026-11-24 | `ActivityInfo` full API + placeholder caveat | verified — `activityinfo.h` |
| 2026-11-24 | `Plasmoid.configuration` read/write pattern | verified — libplasma `config` example applet |
| 2026-11-24 | `SortMode` enum values | **UNVERIFIED** — follow-up R-01 |
| 2026-11-25 | `PlasmaExtras.Menu` API (`status`/`statusChanged`/`PopupPlacement`, no `closed` signal) | verified — libplasma `qmenu.h` + notifications `EditContextMenu.qml` (fix for the on-target `onClosed` error) |
| 2026-11-25 | task manager QML patterns: menu lifecycle, `makeModelIndex`, `data()`, `requestAddLauncher` | verified — plasma-desktop `applets/taskmanager/qml/ContextMenu.qml`, `main.qml`, `Task.qml` |
