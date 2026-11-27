# AeroDock — Verification Plan

Stage P0 deliverable. This matrix defines how each development stage is
accepted. A stage is complete only when every check in its section passes;
no check may be waived retroactively (specification § 9, § 10). "Do not
claim that something works unless it has actually been verified" is the
operative rule.

## 1. Test environment

- Manjaro Linux (or equivalent) with KDE Plasma 6.0–6.3, Qt 6.6+.
- Packages: `base-devel cmake extra-cmake-modules plasma-desktop
  kdeplasma-addons plasma-workspace kpackage plasma-sdk` (the latter two
  provide `kpackagetool6`-related tooling and `plasmoidviewer`; see
  `docs/01-research.md` § 8 for the dependency map).
- Wayland session (primary) — X11 only as a smoke environment, never the
  reference (spec § 1).

## 2. P0 — Research and architecture (current stage)

### 2.1 Structural validation (automated)

Run from the repository root:

```bash
python3 tests/validate.py
```

| # | Check | Pass criterion |
| --- | --- | --- |
| P0-01 | required files present | all paths in the checker's manifest exist |
| P0-02 | `package/metadata.json` parses | valid JSON; `KPlugin.Id == com.aerodock.plasma`; top-level `KPackageStructure == "Plasma/Applet"`; `X-Plasma-API-Minimum-Version >= 6.0`; forbidden legacy keys absent |
| P0-03 | `package/contents/ui/main.qml` | root is `PlasmoidItem`; imports `org.kde.plasma.plasmoid` unversioned; no versioned `org.kde.*` imports; SPDX header present |
| P0-04 | `package/contents/config/main.xml` | well-formed XML; root `kcfg`; every `entry` has `name` and a known `type`; int defaults within min/max |
| P0-05 | config plumbing | every `Plasmoid.configuration.<key>` referenced in QML exists in the schema |
| P0-06 | `CMakeLists.txt` | reads the plugin id from metadata; calls `plasma_install_package` |
| P0-07 | docs present and non-trivial | `docs/01..03` exist with content |

CI runs the same script on every push (`.github/workflows/validate.yml`).

### 2.2 Build, install, load (manual, on the target system)

| # | Step | Pass criterion |
| --- | --- | --- |
| P0-08 | `cmake -B build -DCMAKE_INSTALL_PREFIX=~/.local -DBUILD_TESTING=OFF && cmake --build build && cmake --install build` | exits 0; installs into `~/.local/share/plasma/plasmoids/com.aerodock.plasma/` |
| P0-09 | `kpackagetool6 -t Plasma/Applet -l \| grep com.aerodock.plasma` | lists the installed applet |
| P0-10 | `plasmoidviewer -a com.aerodock.plasma` | window appears; **no QML warnings/errors on stderr**; label shows the configured icon size |
| P0-11 | change `iconSize` in the widget's config file, re-run viewer | label reflects the new value (proves schema wiring) |
| P0-12 | add to panel: desktop right-click → Add Widgets → AeroDock | widget appears in the panel; tooltip shows "AeroDock"; popup opens on click |
| P0-13 | `kpackagetool6 -t Plasma/Applet -r com.aerodock.plasma` | removal exits 0 |

Acceptance for P0: P0-01 … P0-13 all pass. P0-08–P0-13 are recorded in
the test log (section 11) with date, distro/Plasma version and any
observations — they must be executed on the real target machine, not
assumed.

## 3. P1 — Basic dock

| # | Check | Pass criterion |
| --- | --- | --- |
| P1-01 | pinned apps render | every entry of `pinnedLaunchers` shows an icon, in order, with themed icons |
| P1-02 | launch on click | clicking a pinned icon starts the app |
| P1-03 | running indicator | app icon gains a running indicator when its app has ≥ 1 window |
| P1-04 | layout | centered, content-based width, bottom panel placement, configurable size/spacing |
| P1-05 | idle CPU | with no interaction, dock causes no measurable CPU in `plasmashell` (spot check, formal numbers are P6) |
| P1-06 | structural regression | `tests/validate.py` still passes |

### 3.1 P1.1 — Dock view extraction (architectural sub-stage)

| # | Check | Pass criterion |
| --- | --- | --- |
| P1.1-V1 | structural | `tests/validate.py` passes including the P1.1 section (no `Plasmoid.*` inside DockView or its leaves; host wiring present) |
| P1.1-V2 | dock loads | widget renders identically to P1 (icons, background, empty-state) |
| P1.1-V3 | no behavior regression | launch (LMB/MMB), pin/unpin, reorder, tooltips, hover, config dialog all work as in P1 |
| P1.1-V4 | logs | no QML errors/warnings from AeroDock files in `journalctl --user` after loading and exercising the dock |

P1.1-V2…V4 run together with the P1 re-test on the target machine (one
install, one pass through sections 3 and 3.1).

## 4. P2 — Window management

| # | Check | Pass criterion |
| --- | --- | --- |
| P2-01 | tasks appear/close | opening/closing windows adds/removes icons without stale rows |
| P2-02 | activation | clicking a running app's icon activates its (last-used) window |
| P2-03 | grouping | N > threshold windows of one app collapse into one icon (per `groupingAppIdBlacklist` exceptions) |
| P2-04 | window menu | context menu lists windows by title; close toggles work; "new instance" launches |
| P2-05 | minimized/maximized/fullscreen | icons/indicators stay correct through state changes |
| P2-06 | app termination (SIGKILL) | icon removed, no dangling references |
| P2-07 | rapid churn | open/close 20 windows over ~10 s; no duplicates, no frozen UI |

## 5. P3 — Virtual desktops and Activities

| # | Check | Pass criterion |
| --- | --- | --- |
| P3-01 | current-desktop filter | switching desktops changes the visible set instantly; pinned icons stay |
| P3-02 | all-desktops windows | a window pinned to "all desktops" appears exactly once |
| P3-03 | all-desktops mode | mode "All Desktops" shows every app; clicking activates a window on another desktop |
| P3-04 | rapid switching | 10 desktop switches in 5 s; no duplicates, no missing apps, no lag |
| P3-05 | moving a window | moving a window between desktops updates the dock |
| P3-06 | pinning survives | pinning/order unchanged after desktop switching and session restart |
| P3-07 | activities (best effort) | with activities enabled, activity filtering works; if unavailable, `activitiesIntegration=false` degrades gracefully (documented) |

## 6. P4 — Animations and interactions

| # | Check | Pass criterion |
| --- | --- | --- |
| P4-01 | three magnification modes | none / subtle / parabolic selectable; visually distinct |
| P4-02 | event-driven | animations trigger on hover/enter only; zero animation activity when idle (no timer-driven loops) |
| P4-03 | duration cap | `animationDuration` clamped to schema bounds (0–500 ms) |
| P4-04 | no regressions | P1–P3 matrices re-pass |

## 7. P5 — Design and settings

| # | Check | Pass criterion |
| --- | --- | --- |
| P5-01 | all schema keys bound | every entry in `main.xml` has a visible effect in the UI |
| P5-02 | persistence | settings survive logout/login and `plasmashell --replace` |
| P5-03 | themes | light/dark/auto themes switch correctly; translucency/blur within documented limits (R-03) |
| P5-04 | monitor changes | unplug/replug a monitor: dock recovers without manual reload |
| P5-05 | multi-monitor | per-panel instances behave independently |

## 8. P6 — Optimization, testing and release

| # | Check | Pass criterion |
| --- | --- | --- |
| P6-01 | full regression | P1–P5 matrices pass end-to-end |
| P6-02 | performance measured | incremental dock cost recorded with the protocol in § 9 |
| P6-03 | documentation | README install/usage/troubleshooting verified on a clean Manjaro user account |
| P6-04 | packaging | user-level install and uninstall work from the release tarball/commit |

## 9. Performance measurement protocol (P6)

Per the specification: do not invent RAM or CPU numbers, and distinguish
the dock's *incremental* consumption from the shell's overall
consumption. Protocol:

1. Log in to a Wayland session with a default panel, dock **not**
   installed; let the session settle for 5 minutes.
2. Record `plasmashell` RSS (`grep VmRSS /proc/$(pidof plasmashell)/status`)
   and CPU (`top -b -n1 -p $(pidof plasmashell)`) three times, 60 s apart.
3. Install the dock into the panel with the same desktop content; settle
   5 minutes; record the same three samples.
4. The **delta** (dock-present minus dock-absent) is the reported
   incremental cost. Record plasma/qt versions, icon count, and desktop
   count with the numbers.
5. Repeat with 10 rapid desktop switches to capture the worst-case
   transient.

Report the numbers in the release notes with the environment; never
extrapolate them to other machines.

## 10. Regression policy

- `tests/validate.py` (structural) runs on every push.
- Each stage's manual matrix is re-run before starting the next stage
  (spec § 10 "No regressions in previously completed stages").
- Any failing check blocks the next stage and becomes a tracked issue
  until resolved.

## 11. Test log

| Date | Stage | Checks run | Environment | Result | Notes |
| --- | --- | --- | --- | --- | --- |
| 2026-11-25 | P0 | P0-01 … P0-07 (automated) | repository / CI | recorded at push time | first structural run |
| — | P0 | P0-08 … P0-13 (manual) | target machine: pending | — | to be executed on Manjaro target |
| 2026-11-24 | P1 | P1-06 structural (automated, 56/56) | repository / CI | pass | P0 suite re-run + P1-01…P1-03 |
| 2026-11-25 | P1 | install + load (user report) | Manjaro, Plasma 6 | load OK, 2 QML errors | context menu failed to instantiate (`PlasmaExtras.Menu` has no `onClosed`); fixed via Status API (TD-009), checks extended to 58, re-test pending |
| 2026-11-25 | P1.1 | P1.1-V1 structural (automated, 85/85) | repository / CI | pass | DockView extracted; 27 new boundary checks (P1.1-01…P1.1-06); P0+P1 suites re-run |
| — | P1/P1.1 | P1-01…P1-05 + P1.1-V2…V4 (manual) | target machine: pending | — | one install, one pass through § 3 and § 3.1 (includes the TD-009 fix re-test) |
