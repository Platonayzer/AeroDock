# AeroDock — P0 Research Report (verified APIs)

Stage: **P0 — Research and Architecture**
Date: 2026-11-24
Target: Manjaro Linux, KDE Plasma 6 (Wayland), Qt 6.6+

Every API listed below was verified against a primary source during P0
(no invented APIs). Each entry names the source it was verified against.

---

## 1. Widget packaging (KPackage / Plasma Applet)

### 1.1 metadata.json

Verified against the official KDE tutorial
<https://develop.kde.org/docs/plasma/widget/setup/> and the porting guide
<https://develop.kde.org/docs/plasma/widget/porting_kf6/>, plus the
upstream task manager applet metadata
(`plasma-desktop/applets/taskmanager/metadata.json`).

Required / important keys for Plasma 6:

| Key | Value for AeroDock | Notes |
| --- | --- | --- |
| `KPlugin.Id` | `com.aerodock.plasma` | folder name under `~/.local/share/plasma/plasmoids/` must match |
| `KPlugin.Name` | `AeroDock` | shown in "Add Widgets" |
| `KPlugin.Category` | `Windows and Tasks` | same category upstream task manager uses |
| `KPlugin.Version` | `0.1.0` | |
| `KPlugin.License` | `GPL-2.0+` | |
| `KPackageStructure` | `Plasma/Applet` | **replaces** the old `ServiceTypes` |
| `X-Plasma-API-Minimum-Version` | `"6.0"` | **required**; without it the widget is treated as Plasma 5 and hidden from the UI |

Plasma 6 changes verified in the porting guide:

- `X-Plasma-MainScript` must be **removed**; `contents/ui/main.qml` is
  always the entry point.
- `X-Plasma-API` must be **removed**.
- Old `metadata.desktop` files are converted with `desktoptojson`
  (not needed for AeroDock, which starts from JSON).

### 1.2 Directory layout

Verified in the same tutorial:

```
package/
├── metadata.json
└── contents/
    ├── ui/            # main.qml + all QML components
    └── config/        # main.xml (KConfig XT schema), config.qml (tabs)
```

`config.qml` defines the configuration-dialog tabs; each tab loads a QML
layout such as `ui/configGeneral.qml`. A barebones widget needs only
`metadata.json` + `contents/ui/main.qml` — which is what the P0 skeleton
ships (plus `config/main.xml` for the one key it already reads).

### 1.3 Install / uninstall / test commands

Verified from `kpackage` sources (`src/kpackagetool/options.h`,
`kpackagetool.cpp`, KDE/kpackage on GitHub):

```bash
kpackagetool6 -t Plasma/Applet -i package    # install (user level)
kpackagetool6 -t Plasma/Applet -u package    # upgrade
kpackagetool6 -t Plasma/Applet -r com.aerodock.plasma   # remove
kpackagetool6 -t Plasma/Applet -l            # list
```

Short options: `-i/--install`, `-u/--upgrade`, `-r/--remove`,
`-t/--type`, `-l/--list`, `-g/--global`, `-p/--packageroot`.

Testing (verified from <https://develop.kde.org/docs/plasma/widget/testing/>):

```bash
plasmoidviewer -a com.aerodock.plasma     # needs plasma-sdk
plasmawindowed com.aerodock.plasma        # preinstalled
plasmashell --replace                     # final check
```

`plasmoidviewer -a <dir>` can run an **uninstalled** package directly —
useful for development iterations.

### 1.4 CMake integration

`plasma_install_package(package <id>)` — verified in
`plasma-workspace` applets at tags v6.1.0 / v6.3.0
(e.g. `applets/digital-clock/CMakeLists.txt`) and in the third-party
plasma-panel-colorizer project (same call pattern with
`find_package(Plasma REQUIRED)`).

Note for the future: upstream `master` (Plasma 6.4+) migrated in-tree
applets to an internal `plasma_add_applet()` macro, but
`plasma_install_package` remains the documented way for third-party
widgets and is what the P0 `CMakeLists.txt` uses. If a future Plasma
drops it, the fallback is plain `kpackagetool6 -i package`
(no CMake needed at all for a pure-QML widget).

---

## 2. Plasmoid QML API (Plasma 6)

### 2.1 Root object

Verified in the porting guide and the upstream task manager
`qml/main.qml`:

- Root must be **`PlasmoidItem`** (`import org.kde.plasma.plasmoid`).
- `Plasmoid.compactRepresentation` / `Plasmoid.fullRepresentation` /
  `Plasmoid.preferredRepresentation` live on the **Plasmoid attached
  object** in Plasma 6 (the properties `compactRepresentation`,
  `fullRepresentation`, … also exist directly on the PlasmoidItem root —
  upstream sets them via `Plasmoid.` prefix; both forms appear in
  upstream code; the attached form is the documented one).
- The global context property `plasmoid` (lowercase) still exists and is
  the `Applet` instance; `Plasmoid.configuration.*` reads KConfig XT
  values declared in `contents/config/main.xml`.
- Imports are **unversioned** in Qt 6 (`import org.kde.plasma.plasmoid`,
  not `... 2.0`).

### 2.2 Configuration (KConfig XT)

Verified at <https://develop.kde.org/docs/plasma/widget/configuration/>:

- `contents/config/main.xml` declares entries inside `<group>`; types:
  `Bool`, `Int`, `Double`, `String`, `Color`, `StringList`, `Path`.
- Values persist to `~/.config/plasma-org.kde.plasma.desktop-appletsrc`
  and are readable in QML as `Plasmoid.configuration.<name>` regardless
  of group.
- Config UI uses `configPage.cfg_variableName` aliases in
  `contents/ui/configGeneral.qml` + `contents/config/config.qml` for tabs.
- Colors: prefer empty `String` + fallback to theme color
  (`Kirigami.Theme.textColor`) rather than `Color` with a fixed default —
  matches the tutorial's recommendation and AeroDock's light/dark theme
  requirement.

### 2.3 Theme / units / icons migration (Plasma 5 → 6)

Verified in the porting guide:

| Plasma 5 | Plasma 6 |
| --- | --- |
| `PlasmaCore.Units.*` | `Kirigami.Units.*` |
| `PlasmaCore.IconItem` | `Kirigami.Icon` |
| `PlasmaCore.Svg` / `SvgItem` / `FrameSvgItem` | `KSvg.*` (`import org.kde.ksvg as KSvg`) |
| `PlasmaCore.ColorScope.*` | `Kirigami.Theme.*` |
| `PlasmaCore.DataSource` | `Plasma5Support.DataSource` |
| `PlasmaCore.SortFilterModel` | `KItemModels.KSortFilterProxyModel` |

AeroDock consequence: the dock background uses `KSvg.FrameSvgItem`
(`imagePath: "widgets/panel-background"`) or plain `Rectangle` +
`radius` for the translucent floating look; icons use `Kirigami.Icon`.

### 2.4 Contextual actions (context menu entries of the widget itself)

Verified in the porting guide — Plasma 6 declarative API:

```qml
Plasmoid.contextualActions: [
    PlasmaCore.Action { text: ...; icon.name: ... }
]
```

(This is for the widget's own context menu; per-window context menus
are built in P2 with `PlasmaComponents.Menu` / task manager models.)

---

## 3. Task management (libtaskmanager)

**This is the core subsystem for AeroDock.** Verified against the
`libtaskmanager` sources in plasma-workspace (master, 2026-11):

### 3.1 QML module

- Module URI **`org.kde.taskmanager`**, version 0.1, registered by
  `ecm_add_qml_module(taskmanager URI "org.kde.taskmanager" ...)` in
  `libtaskmanager/CMakeLists.txt` with `GENERATE_PLUGIN_SOURCE`.
- Import style used by the upstream task manager applet
  (`plasma-desktop/applets/taskmanager/qml/main.qml`):
  `import org.kde.taskmanager as TaskManager`.
- The module is shipped by the `plasma-desktop` package on Manjaro.

### 3.2 TasksModel (QML-exposed properties, verified in tasksmodel.h)

Filtering (drive the Current/All desktops modes from §3.3 of the spec):

| Property | Type | Meaning |
| --- | --- | --- |
| `count` | int | row count (notification `countChanged`) |
| `launcherList` | QStringList | pinned launcher URLs, persistable to config |
| `launcherCount` | int | |
| `virtualDesktop` | QVariant | filter target desktop |
| `screenGeometry` | QRect | filter target screen |
| `activity` | QString | filter target activity |
| `filterByVirtualDesktop` | bool | |
| `filterByCurrentVirtualDesktop` | bool | **key for "Current Desktop" mode** |
| `filterByScreen` | bool | multi-monitor stage |
| `filterByActivity` | bool | |
| `filterNotMinimized` / `filterMinimized` / `filterNotMaximized` | bool | |
| `sortMode` | SortMode | |
| `separateLaunchers` | bool | keep pinned block separate |
| `groupMode` | GroupMode | window grouping (P2) |
| `groupInline` | bool | |
| `activeTask` | QModelIndex | |
| `anyTaskDemandsAttention` | bool | unhide triggers |

Invokables (verified): `requestActivate(index)`,
`requestNewInstance(index)`, `requestClose(index)`,
`requestToggleMinimized/Maximized/FullScreen(index)`,
`requestVirtualDesktops(index, desktops)`,
`requestAddLauncher(url)`, `requestRemoveLauncher(url)`,
`launcherPosition(url)`, `makeModelIndex(row, childRow)`,
`syncLaunchers()`.

Upstream binding pattern (from the applet's main.qml):

```qml
TaskManager.TasksModel {
    id: tasksModel
    screenGeometry: Plasmoid.containment.screenGeometry
    activity: activityInfo.currentActivity
    filterByCurrentVirtualDesktop: plasmoid.configuration.showOnlyCurrentDesktop
    filterByScreen: plasmoid.configuration.showOnlyCurrentScreen
    groupMode: ...
    onLauncherListChanged: plasmoid.configuration.launchers = launcherList
}
```

### 3.3 Task data roles (verified in abstracttasksmodel.h, enum AdditionalRoles)

Identity/state roles used by the dock delegates:

- Identity: `AppId`, `AppName`, `GenericName`, `LauncherUrl`,
  `LauncherUrlWithoutIcon`, `StorageId`, `AppPid`, `MimeType`,
  `Decoration` (Qt::DecorationRole – icon).
- Window state: `IsActive`, `IsMinimized`, `IsMaximized`, `IsFullScreen`,
  `IsKeepAbove/Below`, `IsDemandingAttention`, `IsHidden`,
  `StackingOrder`, `LastActivated`.
- Grouping: `IsGroupParent`, `ChildCount`, `IsGroupable`.
- Launcher: `IsLauncher`, `IsStartup`, `HasLauncher`,
  `CanLaunchNewInstance`.
- Virtual desktops: `VirtualDesktops` (QVariantList),
  `IsOnAllVirtualDesktops`, `IsVirtualDesktopsChangeable`.
- Activities: `Activities` (QStringList).
- Geometry: `Geometry`, `ScreenGeometry`.

Role availability notes from the header comments: `WinIdList` ids are
only meaningful in-process on Wayland; `HasLauncher` is only implemented
by `TasksModel`.

### 3.4 Virtual desktop & activity info (verified headers)

`TaskManager.VirtualDesktopInfo` (virtualdesktopinfo.h):

- `currentDesktop: QVariant` (NOTIFY `currentDesktopChanged`)
- `numberOfDesktops: int`
- `desktopIds: QVariantList`
- `desktopNames: QStringList`
- `desktopLayoutRows: int`
- `navigationWrappingAround: int`
- Invokables: `currentDesktopByScreenName(name)`,
  `currentDesktopByScreenGeometry(rect)`

`TaskManager.ActivityInfo` (activityinfo.h):

- `currentActivity: QString` (NOTIFY `currentActivityChanged`)
- `numberOfRunningActivities: int`
- Invokables: `runningActivities()`, `activityName(id)`,
  `activityIcon(id)`

**Virtual desktops vs Activities are separate concepts with separate
APIs** — satisfying spec §3.3/§3.4.

### 3.5 Supporting models (available if needed in later stages)

Verified in the libtaskmanager directory listing: `TaskFilterProxyModel`
(taskfilterproxymodel.h), `TaskGroupingProxyModel`
(taskgroupingproxymodel.h — upstream grouping now largely folded into
TasksModel itself), `FlattenTaskGroupsProxyModel`,
`ConcatenateTasksProxyModel`, `LauncherTasksModel`, `StartupTasksModel`,
`WaylandTasksModel`, `WindowTasksModel`.

---

## 4. Visibility modes (auto-hide etc.)

Findings (KDE community / Plasma 6 release notes, bug 349785, user
reports):

- Panel-level **Auto-hide**, **Dodge Windows** (a.k.a. "Intelligent
  auto-hide" / Intellihide, added in Plasma 6.x as a panel setting) and
  "Windows Can Cover" behaviors are **containment/panel features**, not
  applet features.
- A widget **inside a panel** inherits the panel's visibility mode for
  free. An applet cannot reliably implement its own edge-detection
  auto-hide under Wayland (no global mouse interception).

**Architectural consequence (ADR-005 in 02-architecture.md):**
AeroDock ships as a **panel-based widget** and delegates the three
visibility modes to the host panel; the widget itself stays always
visible within the panel. The config option will be documented as
"managed by the panel". Wayland-compatible by construction; no
unsupported input grabbing.

---

## 5. Floating / centered panel positioning

Plasma 6 panel settings provide: floating mode (inset with margins),
centered alignment, custom length. These are panel (containment)
features the user sets once when creating the panel ("Add Panel →
Floating"). The dock widget therefore does not need to fight for its own
window: inside a floating, centered panel it automatically gets the
macOS-style look.

## 6. Blur

Plasma 6 ships `plasma-workspace/components/` QML (used by the panel
itself). The known-good approach for a plasmoid drawing a translucent
background with optional blur is `KSvg.FrameSvgItem` with the panel
background SVG (which follows the blur setting of the theme), or a
plain translucent `Rectangle` without forcing blur. A dedicated
blur-behind API for arbitrary plasmoids is **not** public; AeroDock
treats "blur" as best-effort: translucent background + theme panel
SVG (documented limitation, spec allows "optional blur").

## 7. Performance-relevant findings

- TasksModel is fully **event-driven** (QAbstractListModel with
  per-row updates; NOTIFY signals on filter properties).
- `LauncherUrlWithoutIcon` role exists specifically as a speed
  optimization (avoid base64 icon fallbacks) — used by upstream.
- `requestPublishDelegateGeometry` exists for tooltip/thumbnail
  window positioning (P4 candidate).
- No polling APIs are needed anywhere in the stack.

## 8. Risks / open points (honest list)

| # | Risk | Mitigation |
| --- | --- | --- |
| R1 | `org.kde.taskmanager` QML module is not a stable public API commitment (community discussions note it's intended mostly for internal use, though widely used by third-party docks) | Pin exact verified property/role names (this doc); wrap all TaskManager usage in one QML component (`TaskDataProvider.qml` in P1) so an API change is a one-file fix |
| R2 | Upstream master (6.4+) moved applets to `plasma_add_applet`; `plasma_install_package` could eventually change | Keep `kpackagetool6` install path documented as fallback; pure-QML widget needs no compiled code |
| R3 | No public per-widget blur API | Best-effort translucent theme background; blur documented as optional/limited |
| R4 | Auto-hide is a panel feature | Ship panel-based; document that visibility modes live in panel settings (spec-compatible: "Use appropriate Wayland-compatible Plasma integration") |
| R5 | This P0 sandbox has no Plasma/Qt toolchain (Debian container, no Qt6 packages) | Structural validation script (`tests/validate.py`); on-target build/install steps are documented and must be executed on Manjaro as the first P1 action |

## 9. Source list (all opened during P0)

1. KDE Plasma Widget tutorial — Setup:
   <https://develop.kde.org/docs/plasma/widget/setup/>
2. KDE Plasma Widget tutorial — Configuration:
   <https://develop.kde.org/docs/plasma/widget/configuration/>
3. KDE Plasma Widget tutorial — Testing:
   <https://develop.kde.org/docs/plasma/widget/testing/>
4. Porting Plasmoids to KF6:
   <https://develop.kde.org/docs/plasma/widget/porting_kf6/>
5. plasma-workspace `libtaskmanager/CMakeLists.txt` (QML module URI):
   <https://github.com/KDE/plasma-workspace/tree/master/libtaskmanager>
6. plasma-workspace `libtaskmanager/tasksmodel.h` (properties/invokables):
   <https://github.com/KDE/plasma-workspace/blob/master/libtaskmanager/tasksmodel.h>
7. plasma-workspace `libtaskmanager/abstracttasksmodel.h` (roles):
   <https://github.com/KDE/plasma-workspace/blob/master/libtaskmanager/abstracttasksmodel.h>
8. plasma-workspace `libtaskmanager/virtualdesktopinfo.h`,
   `activityinfo.h`
9. plasma-desktop task manager applet `qml/main.qml` (usage patterns):
   <https://github.com/KDE/plasma-desktop/tree/master/applets/taskmanager>
10. plasma-desktop task manager `metadata.json`, `main.xml`
11. kpackage `src/kpackagetool/{kpackagetool.cpp, options.h}` (CLI):
    <https://github.com/KDE/kpackage/tree/master/src/kpackagetool>
12. plasma-workspace v6.1.0/v6.3.0 `applets/digital-clock/CMakeLists.txt`
    (`plasma_install_package` usage)
13. plasma-panel-colorizer (third-party Plasma 6 widget CMake pattern):
    <https://github.com/luisbocanegra/plasma-panel-colorizer>
14. KDE community Plasma 6 notes (Dodge Windows / Intellihide):
    <https://community.kde.org/Plasma/Plasma_6>
