# AeroDock

A lightweight, native application dock (macOS-style) for KDE Plasma 6 —
implemented as a pure-QML Plasma widget (plasmoid).

> **Status: P1.1 — Dock View Extraction (implemented, pending on-target
> testing).** P0 delivered verified API research, architecture and an
> installable skeleton. P1 delivered the working dock: pinned apps,
> launching, pin/unpin, reordering, tooltips, hover feedback and a config
> dialog. P1.1 extracted the dock UI into a reusable `DockView` component
> with no applet-root dependencies — the preparation for the custom panel
> containment (P2). Window grouping, desktop filtering and animations
> arrive in P2–P4 (see `docs/`).

## Requirements (target system)

- Manjaro Linux (or any distro with KDE Plasma 6.0–6.3 and Qt 6.6+)
- Packages:

```bash
sudo pacman -S --needed base-devel cmake extra-cmake-modules \
    plasma-desktop kdeplasma-addons kpackage
```

(`plasma-workspace` provides the Task Manager QML module
`org.kde.taskmanager` via `libtaskmanager`; `plasma-desktop` provides the
panel and desktop containments that host the widget; `kpackage` provides
`kpackagetool6`.)

## Build and install (user-level)

From the repository root:

```bash
cmake -B build -DCMAKE_INSTALL_PREFIX=~/.local -DBUILD_TESTING=OFF
cmake --build build
cmake --install build
```

Alternative without CMake (kpackagetool6 only):

```bash
kpackagetool6 -t Plasma/Applet -i package
```

After installing, restart Plasma (or log out/in), then add the widget:
right-click the desktop → *Add Widgets* → **AeroDock**, and drag it into a
panel. For quick testing without touching your session:

```bash
plasmoidviewer -a com.aerodock.plasma            # needs plasma-sdk
plasmawindowed com.aerodock.plasma
```

## Uninstall

```bash
kpackagetool6 -t Plasma/Applet -r com.aerodock.plasma
```

or `cmake --build build --target uninstall` if installed via CMake.

## Layout

```
AeroDock/
├── CMakeLists.txt          # plasma_install_package wrapper
├── package/                # everything here is installed as the widget
│   ├── metadata.json       # KPlugin metadata, Plasma/Applet structure
│   └── contents/
│       ├── ui/
│       │   ├── main.qml            # PlasmoidItem host: TasksModel, pinning, Layout
│       │   ├── DockView.qml        # visual dock (reusable, no Plasmoid access)
│       │   ├── DockBackground.qml  # rounded translucent background
│       │   ├── DockIcon.qml        # icon delegate (tooltip, hover, indicator)
│       │   ├── DockContextMenu.qml # pin/unpin, new window, move, configure
│       │   ├── config.qml          # config dialog pages
│       │   └── ConfigGeneral.qml   # appearance page
│       └── config/main.xml # KConfig XT schema
├── docs/
│   ├── 01-research.md          # verified API research (sources)
│   ├── 02-architecture.md      # architecture + decision records
│   ├── 03-verification-plan.md # test matrix per stage
│   └── technical-decisions.md  # P1/P1.1 implementation decisions
├── stages/
│   ├── P1-basic-dock.md        # P1 status, tests, limitations
│   └── P1.1-dock-view.md       # P1.1 boundary, verification, limitations
├── src/                    # reserved for optional C++ (empty)
└── tests/
    └── validate.py         # structural validation (P0+P1+P1.1, 85 checks)
```

## Using the dock

- **Add apps**: launch an application, right-click its dock icon →
  *Pin to AeroDock*. Pinned apps stay in the dock after logout.
- **Reorder**: right-click → *Move left / Move right*.
- **Launch**: left click (activate), middle click (new window).
- **Configure**: right-click → *Configure AeroDock…* — icon size, spacing,
  background opacity, corner radius and theme mode.

## Documentation

- `docs/01-research.md` — every Plasma 6 / TaskManager API the project
  will use, verified against upstream sources, with links.
- `docs/02-architecture.md` — component architecture and ADRs.
- `docs/03-verification-plan.md` — per-stage acceptance tests.

## License

GPL-2.0-or-later.
