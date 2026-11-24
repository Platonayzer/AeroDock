# AeroDock — Verification Plan (per stage)

Stage: **P0**
How to read this: every stage has (A) automated checks runnable
anywhere and (B) on-target manual checks for the Manjaro + Plasma 6
(Wayland) machine. A stage is done only when all its checks pass.

---

## P0 — Research and Architecture

### A. Automated (executed in this stage)

| # | Check | Result |
| --- | --- | --- |
| A1 | `package/metadata.json` is valid JSON, has `KPlugin.Id`, `Name`, `Category`, `KPackageStructure: Plasma/Applet`, `X-Plasma-API-Minimum-Version: 6.0` | PASS (tests/validate.py) |
| A2 | `contents/config/main.xml` is well-formed XML with `<kcfgfile/>` and at least one `<entry>` | PASS |
| A3 | `contents/ui/main.qml` root object is `PlasmoidItem`, imports are unversioned KDE modules, braces/parens balance | PASS |
| A4 | No forbidden patterns: `X-Plasma-MainScript`, `metadata.desktop`, versioned `org.kde.*` imports, `PlasmaCore.Units`, `Timer {}` | PASS |
| A5 | Every property/role used in `main.qml` appears in the verified API table (`docs/01-research.md` §3) | PASS (manual cross-check, documented) |
| A6 | `CMakeLists.txt` uses `plasma_install_package(package <id>)` with id read from metadata.json | PASS |

### B. On-target (first actions of P1, on the Manjaro machine)

| # | Check | Command / action | Expected |
| --- | --- | --- | --- |
| B1 | Package installs | `kpackagetool6 -t Plasma/Applet -i package` | exit 0, listed by `-l` |
| B2 | Widget loads | `plasmoidviewer -a com.aerodock.plasma` | window appears, no QML errors in stderr |
| B3 | Plasmashell accepts it | add to a panel in a live session | icon row renders; tooltip shows task count |
| B4 | Upgrade path | edit file, `kpackagetool6 -u package` | new version replaces old |

## P1 — Basic Dock

- B: pinned app renders without any window open; click launches;
  running indicator appears; launcher pinned via config file survives
  `plasmashell --replace`.
- A: validate.py extended — every QML file parses; `DockIcon.qml`,
  `DockBackground.qml`, `DockLayout.qml` exist and reference only
  verified APIs.
- Perf gate: idle CPU of plasmashell with dock installed == idle CPU
  without dock (measure with `top`/`perf` over 60 s; delta ≈ 0).

## P2 — Window management

- B: two windows of one app → one icon with group indicator; click
  cycles; context menu lists both windows; Close works; Minimize /
  Maximize / Fullscreen toggles reflect immediately; closing all windows
  leaves a pinned launcher, removes an unpinned one.
- B: rapid open/close loop (10×) of an app — no stale icons, no errors
  in `plasmashell` journal.

## P3 — Virtual desktops & Activities

- B (Current Desktop mode): open window on desktop 2, switch 1↔2 with
  Ctrl+Meta+←/→ rapidly (~20 switches); dock set updates every time,
  pinned block never duplicates; window set to "On All Desktops" shown
  exactly once on every desktop.
- B (All Desktops mode): window from another desktop can be activated
  from the dock (KWin switches desktop); multiple windows of one app
  selectable.
- B (Activities): with ≥2 activities, `filterByActivity` keeps only the
  current activity's windows; pinned apps remain.
- A: validate.py — no code path treats `VirtualDesktopInfo` and
  `ActivityInfo` as interchangeable (grep-level check).

## P4 — Animations

- B: three magnification modes selectable; mode "none" performs zero
  animations (verify with `QSG_RENDER_TIMING=1`: no continuous frames at
  idle); parabolic mode scales neighbors with falloff; animation stops
  completely when pointer leaves.
- Perf gate: idle CPU still ≈ 0; hover burst < 5% one core.

## P5 — Design & settings

- B: every setting from spec §6 exists in the config dialog and
  persists across session restart; light/dark themes both readable;
  icon size/spacing live-update.
- A: validate.py — every `main.xml` entry is referenced by at least one
  QML binding (no dead keys, ADR-006).

## P6 — Optimization, testing & release

- B: full regression pass of P1–P5 checklists; monitor
  connect/disconnect; resolution change; theme change; plasmashell
  restart during pinned apps.
- Measurement protocol (spec §4): record plasmashell RSS/CPU without
  dock, add dock, record again — report the **delta**; document method.
- Docs complete: install/build/remove/troubleshooting (README).

## Regression rule

Any change in stage N re-runs stage N-1's B-checks on the target
machine before the stage is declared complete (spec §10: no regressions
in previously completed stages).
