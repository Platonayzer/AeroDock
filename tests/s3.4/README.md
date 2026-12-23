# AeroDock — S3.4 runtime test kit (context menu, pinning & reordering)

This kit verifies the **S3.4** contract on the target Manjaro KDE Plasma 6.8
Wayland machine:

- the Panel containment loads the S3.4 UI without QML errors;
- a **right click** on a dock item opens a context menu — and only that
  (no left/middle S3.3 action fires for the right click);
- an **unpinned running application** can be **pinned to the Dock** from its
  context menu (no duplicate is ever created);
- a **pinned application** can be **removed from the Dock** from its context
  menu — its running windows keep running (nothing is closed);
- the **order of pinned launchers** can be changed with **Move earlier** /
  **Move later**, offered only when the move is valid (never for the first
  launcher's "earlier" or the last launcher's "later", never for unpinned
  windows);
- every change persists through the existing S3.1 mechanism and survives a
  Plasma session restart, order included;
- the menu closes cleanly (no menu stays visible, no objects accumulate),
  model changes while the menu is open never cause stale-row operations;
- the S3.3 interactions, the S3.2 visual indicators and the S2 geometry
  remain intact.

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
  files first — used here to create a known pinned ORDER for the reorder
  rows).
- **Two steps restart plasmashell** (`systemctl --user restart
  plasma-plasmashell.service`) and the seeding steps ask you to stop/start
  it. A user-level service restart does **not** log you out and does **not**
  close your windows; the shell returns within seconds. Run these steps only
  when you approve.
- Right-clicked menus are real UI: each row below is a real gesture on your
  session (applications get pinned, unpinned and reordered). Nothing in the
  kit closes windows or terminates applications.
- Suggested pinned set for the reorder rows (seeded in step 5, in this
  order): `dolphin`, `konsole`, `kate` (any three installed apps work —
  `s3.1-seed-pinned.sh` refuses values that are not `applications:` ids).
- All commands assume the repository root as the working directory.

## Step 1 — record the environment

```bash
plasmashell --version && kwin_wayland --version
pacman -Q plasma-workspace plasma-desktop kwin libplasma qt6-base qt6-declarative
echo "session: $XDG_SESSION_TYPE"; . /etc/os-release && echo "$PRETTY_NAME"
for id in org.kde.dolphin org.kde.konsole org.kde.kate; do
  test -f /usr/share/applications/$id.desktop && echo "$id OK" \
    || echo "MISSING $id — substitute any installed .desktop id below"
done
```

## Step 2 — obtain the S3.4 tree and run the static checks

If your origin has the branch:

```bash
git fetch origin
git checkout feature/aerodock-s3-4-context-menu
git log --oneline -3            # expect: based on the branch that carries the
                                # accepted S3.3 work (feature/aerodock-s3-3-
                                # task-interactions / main @ 97f3d2f)
git diff main...HEAD --stat     # expect: only panel/org.aerodock.panel/
                                # contents/ + tests/validate.py +
                                # tests/s3.3/ + tests/s3.4/ + S3.3_REPORT.md
                                # + S3.4_REPORT.md — nothing under package/
```

Otherwise unpack the delivered S3.4 archive over a clean checkout of the
S3.3 state — or copy its changed files by hand — and verify the same
`git diff` shape.

Then the static gate (both cases):

```bash
python3 tests/validate.py       # expect: ALL checks green, including the new
                                # S3.4 section (the narrowly amended checks
                                # are S3-04, S3.2-06, S3.3-03 and S3.3-08 —
                                # dated comments in validate.py, and
                                # S3.4_REPORT.md § F)
```

## Step 3 — install the updated package

```bash
kpackagetool6 --type Plasma/Applet --upgrade panel/org.aerodock.panel
kpackagetool6 --type Plasma/Applet --list | grep -i aerodock
```

## Step 4 — first start: clean load, zero QML errors

```bash
systemctl --user restart plasma-plasmashell.service
sleep 5
journalctl --user -b -u plasma-plasmashell.service --since -5min \
  | grep -iE "aerodock|taskmanager|error|warn" \
  || echo "no AeroDock/taskmanager/QML errors"
```

| # | Row | Expected |
| --- | --- | --- |
| — | The containment loads the S3.4 UI | the dock renders exactly as in S3.3 (no visual change: the menu is created only on demand); zero AeroDock lines in the grep above |

## Step 5 — seed a known pinned order for the reorder rows

```bash
systemctl --user stop plasma-plasmashell.service
bash tests/s3.1/s3.1-seed-pinned.sh \
  "applications:org.kde.dolphin.desktop,applications:org.kde.konsole.desktop,applications:org.kde.kate.desktop"
systemctl --user start plasma-plasmashell.service
sleep 5
bash tests/s3.1/s3.1-verify-pinned.sh
```

The dock now shows three pinned launchers in the order Dolphin, Konsole,
Kate (nothing running yet).

## Step 6 — the menu on an unpinned running application (rows R1–R3)

Launch System Settings from the application launcher (a running, unpinned
app).

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R1 | Right-click an unpinned running application | right-click the System Settings tile | a context menu opens on that tile with exactly **`Pin to Dock`** — no `Remove from Dock`, no `Move earlier/later` (it is not pinned); **no window is raised, minimized or launched by the right click** (the S3.3 actions stay bound to left/middle) |
| R2 | Pin an application | click `Pin to Dock` | the menu closes; System Settings' tile moves into the **pinned section** at its end (after Kate) while its window keeps running there; the other pins keep their order; `tests/s3.1/s3.1-verify-pinned.sh` (or `kreadconfig6`) shows the new entry appended to `[Pinned]` `pinnedLaunchers` |
| R3 | Pin the same application again | right-click the same tile again and click `Pin to Dock` — or, unpinned case, pin a second app whose .desktop resolves to the same app — the duplicate path is the same | **no duplicate** is created (the model merges/rejects equal URLs natively); the pinned section and the config list are unchanged |

## Step 7 — the menu on a pinned launcher (rows R4–R5)

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R4 | Right-click a pinned launcher | right-click the Dolphin tile (not running) | the menu offers exactly **`Remove from Dock`**, **`Move earlier`** and **`Move later`** (Dolphin is neither first nor last), and **no `Pin to Dock`** (mutually exclusive); right-click the RUNNING System Settings tile of step 6 — the same `Remove from Dock` appears (a running pinned app is still pinned: identity is the launcher URL, not the row type) |
| R5 | Unpin an application with a running window | click `Remove from Dock` on the running System Settings tile | the launcher disappears from the pinned section; the System Settings **window keeps running** — its tile simply moves after the pinned section (nothing closes, no application is terminated); the config list loses exactly that one entry |

## Step 8 — reordering (rows R6–R9)

Re-seed the three pins if step 7 changed them (step 5, then restart), so the
order is again Dolphin, Konsole, Kate.

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R6 | Move a launcher earlier | right-click the Konsole tile → `Move earlier` | the menu closes; the pinned order becomes Konsole, Dolphin, Kate — only within the pinned section, running apps and windows untouched; the config list reflects the new order |
| R7 | Move a launcher later | right-click the Konsole tile → `Move later` | the order returns to Dolphin, Konsole, Kate; the config list reflects it |
| R8 | Move the first launcher earlier | right-click the first launcher (Dolphin) | the menu offers **no `Move earlier`** at all (the item is hidden, not just disabled) |
| R9 | Move the last launcher later | right-click the last launcher (Kate) | the menu offers **no `Move later`** at all |

Optional: launch the app of a running PINNED launcher (e.g. left-click the
pinned Dolphin tile) and repeat R6/R7 on its running tile — the move must
work there too (the window row standing in at the launcher's slot is moved;
the pinned order — not the tasks area — changes).

## Step 9 — persistence across a session restart (row R10)

```bash
systemctl --user restart plasma-plasmashell.service
sleep 5
bash tests/s3.1/s3.1-verify-pinned.sh
```

| # | Row | Expected |
| --- | --- | --- |
| R10 | Pinned launchers and their order survive a restart | the dock shows the SAME pinned launchers in the SAME order as before the restart; `s3.1-verify-pinned.sh` prints the same list (the S3.1 two-way sync wrote every menu change to `[Pinned]` `pinnedLaunchers` and loads it back — no empty default overwrote it) |

## Step 10 — grouped applications and S3.3 coexistence (rows R11–R13)

Open two or three windows of one app (e.g. two Dolphin windows) so its tile
becomes a group tile (badge, S3.2).

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R11 | Right-click a grouped application | right-click the Dolphin group tile | the menu opens on the group tile with the launcher items of the GROUP'S APPLICATION (pinned Dolphin → `Remove from Dock` + moves; unpinned group → `Pin to Dock`); the group is never treated as an ordinary launcher row for the move (the app's pinned slot moves, its windows untouched); no per-window entries, no close actions (those are S3.5) |
| R12 | Left-click after closing the menu | close the menu (Esc or click elsewhere), then left-click a tile (launcher, running window, group) | the S3.3 behavior is intact: launch / activate / minimize-when-active / restore / group cycling — unchanged |
| R13 | Middle-click after closing the menu | close the menu, then middle-click a launcher tile | the S3.3 new-instance request still works; Shift+left click too — the menu left no state behind |

## Step 11 — menu lifecycle robustness (rows R14–R16)

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R14 | No menu remains visible after closing | open the menu on several tiles; close each with Esc, with a click elsewhere, and with a menu action | every menu fully disappears; no second menu is left open behind another; the dock keeps rendering normally |
| R15 | Repeated open/close does not accumulate objects | open and close the menu on a tile 10–20 times in a row | the dock stays responsive; memory does not creep (each menu destroys itself on `Status.Closed` — no accumulated QML objects) |
| R16 | Model updates while the menu is open | (a) open the menu on a MIDDLE pinned launcher, launch another app from krunner while the menu stays open, then click `Move later`; (b) open the menu on an unpinned running app and close that app's window while the menu is open, then click `Pin to Dock` | no stale-row action: the correct pinned launcher still moves (rows are re-resolved at action time through the launcher URL), the vanished window's pin is either added from its captured URL or a safe no-op — never a wrong row moved, never a QML error |

```bash
journalctl --user -b -u plasma-plasmashell.service --since -5min \
  | grep -iE "aerodock|error|warn" || echo "no AeroDock/QML errors"
```

## Step 12 — regressions: S3.1/S3.2/S3.3/S2 (row R17)

```bash
systemctl --user restart plasma-plasmashell.service
sleep 5
bash tests/s3.1/s3.1-verify-pinned.sh
journalctl --user -b -u plasma-plasmashell.service --since -5min \
  | grep -iE "aerodock|error|warn" || echo "no AeroDock/QML errors"
```

| # | Row | Expected |
| --- | --- | --- |
| R17 | The accepted stages remain intact | the pinned list and its order survive (S3.1); icons, running dots, active highlight, minimized dimming, attention bar, group badge, startup spinner all render with the correct states (S3.2); left/middle/Shift clicks behave exactly as in S3.3 (spot-check each once more); rounded translucent background, centered content, adaptive tiles and dynamic width unchanged (S2) — re-run the S2 geometry sweep if in doubt; no QML errors or warnings from AeroDock files in the journal |

## Step 13 — performance spot check (row R18)

```bash
# let the session settle for ~30 s with the dock populated, then sample:
for i in 1 2 3; do ps -o %cpu=,rss=,etime= -C plasmashell; sleep 5; done
```

| # | Row | Expected |
| --- | --- | --- |
| R18 | CPU/RAM shows no meaningful regression | idle plasmashell CPU% and RSS in the same range as the S3.3 state on the same machine (S3.4 adds a third pointer handler per tile and a lazily created menu that exists ONLY between open and close — nothing idle); record the numbers. The structured benchmark belongs to S3.6 (plan § 13) |

## Step 14 — record results; cleanup and rollback

Record the matrix (R1–R18) results wherever you prefer — the recommended
path is `tests/s3.4/results.md` (untracked; commit it only if you want it in
history). Cleanup of the test pins:

```bash
systemctl --user stop plasma-plasmashell.service
bash tests/s3.1/s3.1-seed-pinned.sh --clear
systemctl --user start plasma-plasmashell.service
```

Rollback paths:

- code only, keeping the kit and report:
  `git checkout feature/aerodock-s3-3-task-interactions --
  panel/org.aerodock.panel/contents/` then re-run step 3;
- the whole stage: `git checkout feature/aerodock-s3-3-task-interactions`
  (the branch remains for review);
- remove the branch after review:
  `git branch -D feature/aerodock-s3-4-context-menu` (and, if it exists on
  your origin, `git push origin --delete
  feature/aerodock-s3-4-context-menu`).

## Map: rows → the S3.4 brief's runtime checks

| Brief requirement (§ 11.2) | Row |
| --- | --- |
| Right-click an unpinned running application → menu opens with `Pin to Dock` | R1 |
| Pin an application → it appears in the pinned section | R2 |
| Pin the same application again → no duplicate is created | R3 |
| Right-click a pinned launcher → menu offers `Remove from Dock` | R4 |
| Unpin an application with a running window → launcher removed, application keeps running | R5 |
| Move a launcher earlier → position changes correctly | R6 |
| Move a launcher later → position changes correctly | R7 |
| Move the first launcher earlier → action is unavailable | R8 |
| Move the last launcher later → action is unavailable | R9 |
| Restart the Plasma session → pinned launchers and their order remain unchanged | R10 |
| Right-click a grouped application → menu opens without breaking S3.3 behavior | R11 |
| Left-click after closing the menu → existing S3.3 behavior works | R12 |
| Middle-click after closing the menu → existing S3.3 behavior works | R13 |
| No menu remains visible after closing | R14 |
| Repeated opening and closing does not accumulate QML objects | R15 |
| Model updates while the menu is open do not cause stale-row operations | R16 |
| No QML errors appear | every step's journal command (base row of step 4, R17) |
| Panel geometry and visual indicators remain intact | R17 (with the S2 kit sweep) |
