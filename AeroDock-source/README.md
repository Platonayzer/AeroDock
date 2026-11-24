# AeroDock

A lightweight, native application dock (macOS-style) for KDE Plasma 6 —
implemented as a pure-QML Plasma widget (plasmoid).

> **Status: P0 — Research and Architecture (skeleton).**
> This stage delivers the verified API research, the architecture decision
> records, the verification plan and an installable, loadable project
> skeleton. Dock features arrive in stages P1–P6 (see `docs/`).

## Requirements (target system)

- Manjaro Linux (or any distro with KDE Plasma 6.0–6.3 and Qt 6.6+)
- Packages:

```bash
sudo pacman -S --needed base-devel cmake extra-cmake-modules \
    plasma-desktop kdeplasma-addons kpackage
```

(`plasma-desktop` provides the Task Manager QML module `org.kde.taskmanager`
via `libtaskmanager`; `kpackage` provides `kpackagetool6`.)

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
│       ├── ui/main.qml     # entry point (PlasmoidItem root)
│       └── config/main.xml # KConfig XT schema
├── docs/
│   ├── 01-research.md          # verified API research (sources)
│   ├── 02-architecture.md      # architecture + decision records
│   └── 03-verification-plan.md # test matrix per stage
├── src/                    # reserved for optional C++ (empty in P0)
└── tests/
    └── validate.py         # structural validation run in CI/P0
```

## Documentation

- `docs/01-research.md` — every Plasma 6 / TaskManager API the project
  will use, verified against upstream sources, with links.
- `docs/02-architecture.md` — component architecture and ADRs.
- `docs/03-verification-plan.md` — per-stage acceptance tests.

## License

GPL-2.0-or-later.
