# AeroDock S1 — Runtime Validation Kit

Runtime validation of the `org.aerodock.panel` Panel containment on the
real target system (Manjaro, KDE Plasma 6, Wayland). Stage S1 is a
**validation** stage: the kit runs checks, it does not add features.

The stage contract, expected results and the reporting statuses
(`PASS` / `FAIL` / `BLOCKED` / `NOT TESTED` / `USER CONFIRMATION`) are
defined in `S1_REPORT.md` at the repository root (§13.1–§13.7). The
full manual procedure — including the GUI-only checks (Add Panel menu,
struts, fullscreen) — is `S1_REPORT.md` §6 (User actions required).

## Prerequisites

- A running Plasma 6 Wayland session on the target machine
  (`pgrep plasmashell` finds the shell).
- `bash`, `jq`, `kpackagetool6`, `kreadconfig6`, `journalctl` — all part
  of a stock Manjaro KDE installation.
- The S0 package installed (`kpackagetool6 -t Plasma/Applet -l | grep
  aerodock`). If it is not installed yet:
  `kpackagetool6 -t Plasma/Applet -i ../../panel/org.aerodock.panel`.

Run every script as `bash tests/s1/<script>.sh` (invoking through
`bash` works regardless of the executable bit after cloning).

## Execution order

| # | Script | What it verifies | Changes anything? |
|---|--------|------------------|--------------------|
| 0 | `s1-backup-config.sh`     | makes timestamped backups of `plasmashellrc` + appletsrc | creates `.bak` copies only |
| 1 | `s1-env-collect.sh`       | distro, Plasma/KWin/Qt versions, session type, tool availability | no |
| 2 | `s1-verify-package.sh`    | installed package: listing, metadata, ContainmentType, QML root, parity with the repo | no |
| 3 | `s1-list-panels.sh`      | panels at runtime (`panels()`, `type`, `knownPanelTypes`) + containments/`PlasmaViews` in config | no |
| 4 | `s1-create-test-panel.sh`| script-based creation: `new Panel("org.aerodock.panel")` | **creates one test panel** |
| 5 | `s1-remove-test-panel.sh <id>` | guarded clean removal of that test instance only | **removes that instance** |
| 6 | `s1-restart-plasmashell.sh` | persistence: panel restored after a shell restart, same id, no duplicates | **restarts Plasma Shell (asks first)** |
| 7 | `s1-collect-logs.sh`      | journal evidence: no critical plugin/QML errors | no |

All scripts write their output to `tests/s1/results/` (override with
the `S1_RESULTS_DIR` environment variable). The directory is
git-ignored; send its contents back with the filled report.

## Safety properties (by construction)

- Step 0 runs first and never overwrites an existing backup.
- `s1-remove-test-panel.sh` refuses to remove anything whose
  `[Containments][<id>]` group in the Plasma layout file is not
  `plugin=org.aerodock.panel` — standard Plasma panels can never pass
  the guard.
- `s1-restart-plasmashell.sh` requires an explicit `y` before it
  restarts anything.
- The kit never uninstalls the package and never touches other panels.

## Notes

- All Plasma scripts run through the DBus interface
  `org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript`
  (`s1-eval.sh`); their `print()` output is tagged `[AERODOCK-S1]` and
  read back from the plasmashell journal. If your journal does not
  capture plasmashell output, run the same `.js` files manually in
  `plasma-interactiveconsole` — the output appears in its GUI pane.
- The DBus scripting interface can be disabled by the Plasma
  authorization system (`plasma-desktop/scripting_console`). If
  `s1-eval.sh` reports a DBus error, use `plasma-interactiveconsole`
  for steps 3–5 and note it in the report.
