# Stage P1 — Basic Dock

Status: **implemented; first on-target run on 2026-11-26 (widget loads,
context menu bug found and fixed); full acceptance testing pending.**

## Requirement checklist (specification § 2 / § 7)

| # | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| A1 | Valid Plasma 6 Plasmoid | done (code) | P0 skeleton + P1 UI; metadata/P0-02 checks pass |
| A2 | Follows the P0 architecture | done | single `TasksModel`, pure QML, no C++ (TD-001) |
| A3 | Installs and loads | **needs on-target test** | build path unchanged from P0 (P1-08) |
| A4 | Basic configuration structure | done | `config.qml` + `ConfigGeneral.qml` + schema |
| B1 | Horizontal bottom dock | done | in-panel `RowLayout` (TD-004) |
| B2 | Centered, content-based width | done | `Layout.preferredWidth: dockRow.implicitWidth` |
| B3 | Floating appearance | done | `DockBackground.qml` (rounded, translucent) |
| B4 | Configurable icon size / spacing | done | schema keys + config page |
| B5 | Light/dark themes | done | `themeMode` auto/light/dark/custom |
| B6 | No complex animations | done | one short opacity fade only |
| C1 | Pinned applications shown | done | launcher rows from `TasksModel` |
| C2 | Launch on click | done | `requestActivate(modelIndex)` |
| C3 | Proper app identifiers | done | launcher URLs via `LauncherUrl` roles |
| C4 | Pin / unpin | done | context menu, `requestAdd/RemoveLauncher` |
| C5 | Persistence between sessions | done | `pinnedLaunchers` StringList config (TD-002) |
| D1 | Hover feedback | done | highlight rectangle |
| D2 | Click handling | done | `TapHandler` LMB/MMB/RMB |
| D3 | Tooltips with app names | done | `PlasmaCore.ToolTipArea` |
| D4 | Reordering | done (menu) | move left/right via `move()`+`syncLaunchers()` (TD-003); DnD deferred to P4 |

## Manual test matrix (docs/03-verification-plan.md § 3)

| # | Check | Result |
| --- | --- | --- |
| P1-01 | pinned apps render in order | **pending — target machine** |
| P1-02 | launch on click | **pending — target machine** |
| P1-03 | running indicator | **pending — target machine** |
| P1-04 | layout: centered, content width, bottom | **pending — target machine** |
| P1-05 | idle CPU spot check | **pending — target machine** |
| P1-06 | structural regression | **pass — 58/58 checks** (P0 + P1 suites + menu API guards) |

## Known issues and limitations

1. **Partially tested on a live Plasma session (2026-11-26, Manjaro).**
   The widget installs and loads; the context menu initially failed to
   instantiate (PlasmaExtras.Menu has no `closed` signal) — fixed using
   the verified Status API (TD-009), re-test pending. The remaining
   acceptance criteria (launches apps, pin/unpin, persists pinning, works
   on Wayland) still require the target machine and must be recorded here
   before P1 is called complete.
2. **No drag-and-drop reordering** — menu-based moves only (TD-003).
3. **Running apps without a pinned launcher appear as extra rows** —
   grouping and the window menu arrive in P2; in P1 each window of a
   non-pinned app is a separate icon.
4. **No window previews / grouping / desktop filtering** — out of P1 scope
   by the specification.
5. `plasmoidviewer` is not a panel: to see the dock as intended, add it to
   a real panel (bottom edge recommended).

## Install / test on Manjaro KDE Plasma 6 (Wayland)

```bash
# from the repository root
cmake -B build -DCMAKE_INSTALL_PREFIX=~/.local -DBUILD_TESTING=OFF
cmake --build build
cmake --install build
# or without CMake:
kpackagetool6 -t Plasma/Applet -i package

# restart plasmashell to pick up the new widget, then add it to a panel:
plasmashell --replace & disown
# right-click the panel → Add Widgets → AeroDock

# useful while testing:
journalctl --user -f | grep -i plasmashell   # watch for QML errors
kpackagetool6 -t Plasma/Applet -r com.aerodock.plasma   # uninstall
```
