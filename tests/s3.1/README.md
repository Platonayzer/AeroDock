# AeroDock — S3.1 runtime test kit (TasksModel configuration & pinned-launcher persistence)

This kit verifies the **S3.1** contract on the target Manjaro KDE Plasma 6.8
Wayland machine:

- the Panel containment loads the production `TaskManager.TasksModel`
  configuration without QML errors;
- pinned launchers persist through KConfig XT
  (`[Containments][N][Pinned] pinnedLaunchers`) and round-trip with
  `TasksModel.launcherList` in both directions;
- the saved list survives a plasmashell restart and is never erased by the
  initialization sequence;
- the accepted S2 geometry still works with model-driven content.

Statuses used below: **PASS** (verified, with evidence), **FAIL** (verified
broken), **NOT TESTED** (not yet executed), **USER CONFIRMATION** (decided by
one command/observation on the user's side).

Nothing in this kit is executed automatically by the repository; every step
below is a manual, copy-paste command. **Do not mark any row PASS before it
has actually been observed on the target machine.**

## Step 0 — read first (safety)

- The procedure never deletes your panel, never resets Plasma configuration,
  and never touches pins of other task managers. The only mutating helper is
  `s3.1-seed-pinned.sh`, which
  - writes ONLY the AeroDock containment's own `[Pinned]` group,
  - verifies the target containment's `plugin` is `org.aerodock.panel` first
    (REFUSED otherwise),
  - refuses non-`applications:` values, and
  - backs up both Plasma config files first (`tests/s1/s1-backup-config.sh`).
- **Two steps restart plasmashell** (`systemctl --user restart
  plasma-plasmashell.service`) and the seeding steps ask you to stop/start it.
  A user-level service restart does **not** log you out and does **not** close
  your windows; the shell (panels, desktop) returns within seconds. Run these
  steps only when you approve.
- Seeding is done while plasmashell is **stopped**: a running plasmashell
  holds `plasma-org.kde.plasma.desktop-appletsrc` in memory and its next flush
  can overwrite an external write (the seed script warns if it is running).
- All commands assume the repository root as the working directory.

## Step 1 — record the environment

```bash
plasmashell --version && kwin_wayland --version
pacman -Q plasma-workspace plasma-desktop kwin libplasma qt6-base qt6-declarative
echo "session: $XDG_SESSION_TYPE"; . /etc/os-release && echo "$PRETTY_NAME"
kreadconfig6 --help | head -5    # confirm --file/--group/--key syntax
test -f /usr/share/applications/org.kde.dolphin.desktop && echo "test launcher OK" \
  || echo "MISSING dolphin - use any installed .desktop id in the steps below"
test -f /usr/share/applications/org.kde.konsole.desktop && echo "konsole OK" \
  || echo "MISSING konsole - use any installed .desktop id in the steps below"
```

## Step 2 — check out the branch and run the static checks

```bash
git fetch origin
git checkout feature/aerodock-s3-1-model-config
git log --oneline -3            # expect: on top of 42f7f3d (main)
git diff main...HEAD --stat     # expect: only panel/org.aerodock.panel/contents/
                                # + tests/validate.py + tests/s3.1/ + S3.*_REPORT.md
                                # — nothing under package/
python3 tests/validate.py       # expect: all checks green (S0–S2 sections
                                # re-run unchanged except the two S3.1-amended
                                # TaskManager clauses; the new S3 section)
```

## Step 3 — install the updated package

```bash
kpackagetool6 --type Plasma/Applet --upgrade panel/org.aerodock.panel
kpackagetool6 --type Plasma/Applet --list | grep -i aerodock
```

## Step 4 — first start: clean load, zero QML errors (rows R1–R2)

```bash
systemctl --user restart plasma-plasmashell.service
sleep 5
journalctl --user -b -u plasma-plasmashell.service --since -5min \
  | grep -iE "aerodock|taskmanager|error|warn" \
  || echo "no AeroDock/taskmanager/QML errors"
```

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R1 | Containment loads without QML errors | look at the dock + the journal command above | dock renders as before (tiny/empty capsule or tiles for open windows); zero AeroDock lines in the grep |
| R2 | Model initializes successfully | with windows open: Dolphin, one more app | one placeholder-styled tile per app; closing an app removes its tile, opening adds one (rows = top-level model rows) |

Expected row semantics of the S3.1 model configuration (`GroupApplications` +
`hideActivatedLaunchers` + `launchInPlace` + `separateLaunchers`):
- an app with **one** window → **1** tile;
- an app with **2–3** windows → **1** tile (grouped);
- pinned-not-running apps → 1 tile each, **in front of** the running apps;
- a pinned app that is running → its window/group tile **at the pinned slot**
  (its launcher row is hidden — not two tiles for the same app).

## Step 5 — read the persisted list (row R3)

```bash
bash tests/s3.1/s3.1-verify-pinned.sh
```

| # | Row | Expected |
| --- | --- | --- |
| R3 | The pinned launcher list can be read from configuration | With no pins yet: `pinnedLaunchers = (absent — nothing persisted yet)` and **no `[Pinned]` group damage**. The command also prints the containment id used below (`N=` in step 6 is this id). |

## Step 6 — model receives the saved list; nothing is erased (rows R4, R7)

Do the stop → seed → start sequence (plasmashell must be stopped for seeding —
see step 0):

```bash
systemctl --user stop plasma-plasmashell.service
bash tests/s3.1/s3.1-seed-pinned.sh \
  "applications:org.kde.dolphin.desktop,applications:org.kde.konsole.desktop"
systemctl --user start plasma-plasmashell.service
sleep 5
bash tests/s3.1/s3.1-verify-pinned.sh
```

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R4 | The model receives the saved list | after the start, the dock shows the two pinned tiles **even with both apps closed**, at the front of the row (separateLaunchers) |
| R7 | The list is not accidentally erased during initialization | `s3.1-verify-pinned.sh` still prints both entries after the model initialized (the empty default never overwrote them); launch Dolphin → its pinned tile stays at the same position and becomes the window tile (launchInPlace), still 1 tile for that app |

## Step 7 — model-side changes are persisted (row R5)

Without pin/unpin UI (that is S3.4), the model→config direction is verified
through the model's own normalization: a seeded **duplicate** entry must be
collapsed by `LauncherTasksModel` (duplicate rejection,
`launchertasksmodel.cpp:412-415`), and the collapsed list must be written back
to the config by the `onLauncherListChanged` handler:

```bash
systemctl --user stop plasma-plasmashell.service
bash tests/s3.1/s3.1-seed-pinned.sh \
  "applications:org.kde.dolphin.desktop,applications:org.kde.dolphin.desktop"
systemctl --user start plasma-plasmashell.service
sleep 5
bash tests/s3.1/s3.1-verify-pinned.sh
```

| # | Row | Expected |
| --- | --- |
| R5 | Changes to the model's launcher list are persisted | exactly ONE `applications:org.kde.dolphin.desktop` entry is persisted (the model deduplicated the seeded duplicate and wrote the normalized list back); the dock shows exactly one Dolphin tile. (If the duplicate is not collapsed, the model did not accept/normalize the list — FAIL, record it.) |

## Step 8 — configuration survives a full restart (row R6)

```bash
systemctl --user restart plasma-plasmashell.service
sleep 5
bash tests/s3.1/s3.1-verify-pinned.sh
journalctl --user -b -u plasma-plasmashell.service --since -5min \
  | grep -iE "aerodock|error|warn" || echo "no AeroDock/QML errors"
```

| # | Row | Expected |
| --- | --- |
| R6 | The configuration survives the Plasma session restart | the same single entry (no duplicates, no stale entries, no loss); the same tile set in the dock |

For a full logout/login cycle: log out and back in, run the verify script
again — same expectation.

## Step 9 — basic S2 geometry regression (row R8; NOT the full S2 acceptance)

| # | Row | Check (visual) |
| --- | --- | --- |
| R8a | Panel geometry | dock still centered, floating, with its own rounded translucent background |
| R8b | Adaptive tiles | change panel thickness (e.g. the S2 kit `height=48`/`height=64`) → tiles shrink/grow, never stick out of the capsule |
| R8c | Dynamic width | open/close 2–3 apps → the panel length follows the tile count smoothly (the unchanged `dockRow.implicitWidth → Layout.preferredWidth` chain) |

```bash
bash tests/s2/s2-configure-geometry.sh   # optional, re-applies the S2 kit geometry
```

## Step 10 — record results; cleanup and rollback

Record the matrix (R1–R8) results wherever you prefer — the recommended path
is `tests/s3.1/results.md` (untracked; commit it only if you want it in
history). Cleanup of the test pins:

```bash
systemctl --user stop plasma-plasmashell.service
bash tests/s3.1/s3.1-seed-pinned.sh --clear
systemctl --user start plasma-plasmashell.service
```

Rollback paths:

- code only, keeping the schema and kit:
  `git checkout main -- panel/org.aerodock.panel/contents/ui/main.qml`
  then re-run step 3;
- the whole stage: `git checkout main` (the branch remains for review);
- remove the branch after review:
  `git branch -D feature/aerodock-s3-1-model-config` and
  `git push origin --delete feature/aerodock-s3-1-model-config`.

## Map: rows → the S3.1 brief's runtime checks

| Brief requirement | Rows |
| --- | --- |
| 1. Panel containment loads without QML errors | R1 |
| 2. The model initializes successfully | R2 |
| 3. The pinned launcher list can be read from configuration | R3 |
| 4. The model receives the saved list | R4 |
| 5. Changes to the model's launcher list are persisted | R5 |
| 6. The configuration survives the Plasma session restart | R6 |
| 7. The list is not accidentally erased during initialization | R7 |
| 8. The panel geometry remains functional | R8 |
