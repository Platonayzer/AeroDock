# AeroDock — S3.3 runtime test kit (launching & window interaction)

This kit verifies the **S3.3** contract on the target Manjaro KDE Plasma 6.8
Wayland machine:

- the Panel containment loads the interactive S3.3 UI without QML errors;
- a left click on a pinned, not-running launcher **launches the application**
  (at its pinned slot — the launchInPlace proof);
- a left click **activates** an inactive window, **minimizes** the
  already-active window, and **restores + activates** a minimized window;
- a grouped application activates its **most recently used** child, and
  clicking a group that already holds the active window **cycles** to the
  next child (the verified plasma task-manager semantics);
- **middle click** and **Shift + left click** request a **new instance**;
- clicking a **startup entry** does not launch a duplicate instance;
- the S3.1 pinned persistence, the S3.2 visual indicators and the S2
  geometry remain intact, and no stale model index produces a wrong action.

Statuses used below: **PASS** (verified, with evidence), **FAIL** (verified
broken), **NOT TESTED** (not yet executed), **USER CONFIRMATION** (decided by
one command/observation on the user's side).

Nothing in this kit is executed automatically by the repository; every step
below is a manual, copy-paste command. **Do not mark any row PASS before it
has actually been observed on the target machine.**

## Step 0 — read first (safety)

- The procedure never deletes your panel, never resets Plasma configuration
  and never closes your windows. The only mutating helpers it reuses are the
  existing kits: `tests/s2/s2-configure-geometry.sh` (re-applies the accepted
  S2 geometry to the AeroDock panel only, by type, after backing up both
  Plasma config files) and `tests/s3.1/s3.1-seed-pinned.sh` (writes ONLY the
  AeroDock containment's own `[Pinned]` group, verifies the containment
  plugin first, refuses non-`applications:` values and backs up both config
  files first).
- **Two steps restart plasmashell** (`systemctl --user restart
  plasma-plasmashell.service`) and the pin-seeding steps ask you to
  stop/start it. A user-level service restart does **not** log you out and
  does **not** close your windows; the shell returns within seconds. Run
  these steps only when you approve.
- Unlike S3.2, the tiles are now **interactive**: every click in the matrix
  below is a real gesture on your running session (windows will be raised,
  minimized and launched). Close unrelated work first if that bothers you.
- Suggested application set (the brief's "at least" matrix): one
  single-window app (Dolphin), one multi-window app (Konsole or Firefox —
  open 2–3 windows), one pinned app (any of them), one running-but-unpinned
  app (any app started from the application launcher, e.g. System Settings).
- All commands assume the repository root as the working directory.

## Step 1 — record the environment

```bash
plasmashell --version && kwin_wayland --version
pacman -Q plasma-workspace plasma-desktop kwin libplasma qt6-base qt6-declarative
echo "session: $XDG_SESSION_TYPE"; . /etc/os-release && echo "$PRETTY_NAME"
test -f /usr/share/applications/org.kde.dolphin.desktop && echo "test launcher OK" \
  || echo "MISSING dolphin - use any installed .desktop id in the steps below"
test -f /usr/share/applications/org.kde.konsole.desktop && echo "konsole OK" \
  || echo "MISSING konsole - use any installed .desktop id in the steps below"
```

## Step 2 — obtain the S3.3 tree and run the static checks

If your origin has the branch:

```bash
git fetch origin
git checkout feature/aerodock-s3-3-task-interactions
git log --oneline -3            # expect: based on main @ 97f3d2f (S3.2)
git diff main...HEAD --stat     # expect: only panel/org.aerodock.panel/contents/
                                # + tests/validate.py + tests/s3.3/README.md
                                # + S3.3_REPORT.md — nothing under package/
```

Otherwise unpack the delivered S3.3 archive over a clean checkout of `main`
(S3.2 state) — or copy its changed files by hand — and verify the same
`git diff` shape.

Then the static gate (both cases):

```bash
python3 tests/validate.py       # expect: ALL checks green, including the new
                                # S3.3 section (the one narrowly amended
                                # check is S3.2-06 — see the dated comment in
                                # validate.py and S3.3_REPORT.md §F)
```

## Step 3 — install the updated package

```bash
kpackagetool6 --type Plasma/Applet --upgrade panel/org.aerodock.panel
kpackagetool6 --type Plasma/Applet --list | grep -i aerodock
```

## Step 4 — first start: clean load, zero QML errors (row R1)

```bash
systemctl --user restart plasma-plasmashell.service
sleep 5
journalctl --user -b -u plasma-plasmashell.service --since -5min \
  | grep -iE "aerodock|taskmanager|error|warn" \
  || echo "no AeroDock/taskmanager/QML errors"
```

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R1 | The PanelView loads without QML errors | look at the dock + the journal command above | the dock renders exactly as in S3.2 (icons, indicators, empty-state capsule); zero AeroDock lines in the grep — the S3.3 additions (TaskTools.js, the two TapHandlers) load cleanly |

## Step 5 — launching: pinned launcher (row R2)

Seed a pin first (plasmashell stopped for seeding — see step 0):

```bash
systemctl --user stop plasma-plasmashell.service
bash tests/s3.1/s3.1-seed-pinned.sh \
  "applications:org.kde.dolphin.desktop,applications:org.kde.konsole.desktop"
systemctl --user start plasma-plasmashell.service
sleep 5
```

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R2 | Click a pinned launcher that is not running | left-click the Dolphin tile in the dock | Dolphin **launches**; the tile keeps its exact position and becomes the running tile (running dot appears) — the launchInPlace proof; if the launch is slow, the busy spinner shows on the same tile first |

## Step 6 — window activation (rows R3–R5)

Launch a second, unpinned app from the application launcher (e.g. System
Settings) so it appears as a running-but-unpinned tile.

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R3 | Click an inactive running window | focus System Settings (title bar), then click the System Settings tile | the window is **raised and focused** (no minimize, no new instance) |
| R4 | Click an active window | with System Settings focused, click its tile again | the window is **minimized** (title bar/tasklist proves it; the tile dims to 55 % — the S3.2 indicator) |
| R5 | Click a minimized window | click the minimized System Settings tile | the window is **restored AND focused** in one click |

## Step 7 — grouped applications (rows R6–R7)

Open two or three windows of the same app (e.g. two Dolphin windows: from the
running Dolphin, `File → New Window`, or `Ctrl+N`). The dock shows one tile
with the group badge (S3.2 behavior).

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R6 | Click a group that is not the active app | focus the System Settings window first, then click the Dolphin group tile | the group's **most recently used child window** is raised and focused (not a launcher action, not a new window) |
| R7 | Click an already-active group (cycling) | with a Dolphin window focused, click the group tile again; repeat several times | each click **cycles to the next child window** of the group in stable order (window 1 → 2 → 1 → 2 …), matching the plasma task manager's default group-click behavior; no popup, no menu |

## Step 8 — new-instance gestures (rows R8–R9)

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R8 | Middle-click a supported launcher | middle-click the pinned Konsole tile (app closed) | a **new Konsole instance is launched** (new window appears; the tile shows the second window's presence via the group badge after it opens) |
| R9 | Shift + left-click a supported launcher | Shift+click the pinned Konsole tile (app closed or running) | a **new instance is requested** — exactly one new window per gesture, and **no activation path runs for the same gesture** (no minimize/restore side effects) |

For both rows, optionally repeat on a `SingleMainWindow` application (e.g.
System Settings): the request goes to the application, which decides (focus
the existing window instead of opening a second one); the dock must show no
error — that is the documented safe no-op path.

## Step 9 — startup entries (row R10)

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R10 | Click a startup entry | launch a slow cold-start app (e.g. LibreOffice) **from the dock** and click its spinner tile repeatedly while it is starting | **no duplicate instances** are started; the click is a no-op while `IsStartup` is true (the first launch proceeds normally) |

## Step 10 — close and relaunch (rows R11–R12)

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R11 | Close a running application | close the running System Settings window (title bar) | the tile disappears; the model and the dock update immediately; panel length shrinks (the S2 dynamic-width path) |
| R12 | Launch an application that was previously closed | start System Settings again from the app launcher (it is not pinned) | the correct running tile reappears (icon + dot); a pinned app that was closed shows its launcher tile again at the pinned slot |

## Step 11 — robustness (row R13)

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R13 | Rapid clicks, model changes during interaction | (a) click a tile rapidly 5–10 times; (b) click a group tile while one of its windows is closing; (c) close the app of a tile while clicking it | no crash, no QML error in the journal, no wrong window activated; the delegate keeps working after the model churn (indexes are resolved at click time, never stored) |

```bash
journalctl --user -b -u plasma-plasmashell.service --since -5min \
  | grep -iE "aerodock|error|warn" || echo "no AeroDock/QML errors"
```

## Step 12 — regressions: S3.1 persistence, S3.2 visuals, S2 geometry (row R14)

```bash
systemctl --user restart plasma-plasmashell.service
sleep 5
bash tests/s3.1/s3.1-verify-pinned.sh
journalctl --user -b -u plasma-plasmashell.service --since -5min \
  | grep -iE "aerodock|error|warn" || echo "no AeroDock/QML errors"
```

| # | Row | Expected |
| --- | --- | --- |
| R14 | The accepted stages remain intact | the same pinned list survives the restart (S3.1); icons, running dots, active highlight, minimized dimming, attention bar, group badge and startup spinner all still render with the correct states (S3.2); rounded translucent background, centered content, adaptive tiles and dynamic width unchanged (S2) — re-run the S2 geometry sweep if in doubt |

## Step 13 — performance spot check (row R15)

```bash
# let the session settle for ~30 s with the dock populated, then sample:
for i in 1 2 3; do ps -o %cpu=,rss=,etime= -C plasmashell; sleep 5; done
```

| # | Row | Expected |
| --- | --- | --- |
| R15 | CPU/RAM shows no meaningful regression | idle plasmashell CPU% and RSS in the same range as the S3.2 state on the same machine (S3.3 adds two pointer handlers per tile and a click-time JS call — nothing idle); record the numbers. The structured benchmark belongs to S3.6 (plan § 13) |

## Step 14 — record results; cleanup and rollback

Record the matrix (R1–R15) results wherever you prefer — the recommended
path is `tests/s3.3/results.md` (untracked; commit it only if you want it in
history). Cleanup of the test pins:

```bash
systemctl --user stop plasma-plasmashell.service
bash tests/s3.1/s3.1-seed-pinned.sh --clear
systemctl --user start plasma-plasmashell.service
```

Rollback paths:

- code only, keeping the kit and report:
  `git checkout main -- panel/org.aerodock.panel/contents/` then re-run
  step 3;
- the whole stage: `git checkout main` (the branch remains for review);
- remove the branch after review:
  `git branch -D feature/aerodock-s3-3-task-interactions` (and, if it exists
  on your origin, `git push origin --delete
  feature/aerodock-s3-3-task-interactions`).

## Map: rows → the S3.3 brief's runtime checks

| Brief requirement (§ 10.2) | Row |
| --- | --- |
| Click a pinned launcher that is not running → application launches | R2 |
| Click an inactive running window → window becomes active | R3 |
| Click an active window → window is minimized | R4 |
| Click a minimized window → window is restored and activated | R5 |
| Click a grouped application → most recently active child is activated | R6 |
| Click an already active group → verified KDE group-click semantics (cycling) | R7 |
| Middle-click a supported launcher → new instance is requested | R8 |
| Shift + left-click a supported launcher → new instance is requested | R9 |
| Click a startup entry → no accidental duplicate launch | R10 |
| Close a running application → model and dock update correctly | R11 |
| Launch an application that was previously closed → correct representation appears | R12 |
| No QML errors appear | R1 (+ every step's journal command) |
| No stale model indexes cause incorrect actions; rapid clicks; model changes during interaction | R13 |
| Visual states still update correctly | R14 (with R4's dimming observation) |
| Pinned launchers remain persistent after a session restart | R14 |
| Panel geometry remains stable | R14 (with the S2 kit sweep) |
| CPU/RAM spot check | R15 |
