# AeroDock — S3.6 runtime integration & performance kit

This kit closes S3: it exercises the COMPLETE S3 implementation as one
integrated application — all features together, in combination — and
measures the dock's resource cost on the target machine. It does not
re-run the per-stage acceptance procedures in full (those live in their
own kits: `tests/s3.1/`, `tests/s3.2/`, `tests/s3.3/`, `tests/s3.4/`,
`tests/s3.5/`); it runs the CROSS-FEATURE scenarios those per-stage
kits do not cover, the S2 geometry regression sweep with real content,
and the CPU/RAM measurement protocol.

What is verified here can only be decided on a live session:
integration behavior, geometry with real content, and resource numbers.
The static side of S3.6 (source checks + the behavioral dispatcher
tests) runs anywhere Python 3 and Node.js ≥ 18 are installed:

```bash
python3 tests/validate.py                  # the single static suite
bash tests/s3.6/run-behavior-tests.sh      # dispatcher logic vs mock model
```

Statuses used below: **PASS** (verified, with evidence), **FAIL**
(verified broken), **NOT TESTED** (not yet executed),
**USER CONFIRMATION** (decided by one command/observation on the user's
side). **Do not mark any row PASS before it has actually been observed
on the target machine.**

## Step 0 — read first (safety)

- Rows of this kit close real windows and change the pinned list (pin,
  unpin, reorder). Use disposable windows and save your work; the
  seeded pin list is your own choice — the seeder only writes the
  AeroDock containment's own `[Pinned]` group, verifies the containment
  plugin first and backs up both config files first.
- **Several steps restart plasmashell** (`systemctl --user restart
  plasma-plasmashell.service`). A user-level service restart does not
  log you out and does not close your windows; the shell returns within
  seconds. Run them only when you approve. Nothing in this kit removes
  panels, deletes configuration or changes unrelated settings.
- The performance step never profiles a foreign user session and never
  runs anything privileged beyond `sudo pacman -S --needed sysstat` (the
  sampling tool).

## Step 1 — record the environment

```bash
plasmashell --version && kwin_wayland --version
pacman -Q plasma-workspace plasma-desktop kwin libplasma qt6-base qt6-declarative
echo "session: $XDG_SESSION_TYPE"; . /etc/os-release && echo "$PRETTY_NAME"
```

## Step 2 — obtain the S3.6 tree and run the static gate

If your origin has the branch:

```bash
git fetch origin
git checkout feature/aerodock-s3-6-integration-optimization
git log --oneline -3            # expect: based on the branch that carries the
                                # accepted S3.5 work (feature/aerodock-s3-5-
                                # group-window-menu / main @ 97f3d2f)
git diff main...HEAD --stat     # expect: only panel/org.aerodock.panel/
                                # contents/ + tests/validate.py +
                                # tests/s3.1..s3.6/ + the S3.x_REPORT.md
                                # files — nothing under package/
```

Otherwise unpack the delivered S3.6 archive over a clean checkout of
the S3.5 state — or copy its changed files by hand — and verify the
same `git diff` shape.

Then the static gate (both cases):

```bash
python3 tests/validate.py       # expect: ALL checks green, including the
                                # new S3.6 section
bash tests/s3.6/run-behavior-tests.sh   # expect: 28/28 behavioral
                                # dispatcher scenarios pass (exit 0)
```

The behavioral runner verifies the dispatcher LOGIC (every S3.3 click
rule and S3.5 window action against a mock of the verified model
surface); it does not run QML — the rows below do.

## Step 3 — install the package and start clean

```bash
kpackagetool6 --type Plasma/Applet --upgrade panel/org.aerodock.panel
kpackagetool6 --type Plasma/Applet --list | grep -i aerodock
systemctl --user restart plasma-plasmashell.service
sleep 5
journalctl --user -b -u plasma-plasmashell.service --since -5min \
  | grep -iE "aerodock|taskmanager|error|warn" \
  || echo "no AeroDock/taskmanager/QML errors"
```

| # | Row | Expected |
| --- | --- | --- |
| I1 | Clean load | the dock renders with its pinned set and running apps; zero AeroDock/taskmanager lines in the grep above (the zero-QML-errors gate of every stage kit, now over the whole integrated feature set) |

## Step 4 — seed a known state

```bash
systemctl --user stop plasma-plasmashell.service
bash tests/s3.1/s3.1-seed-pinned.sh \
  "applications:org.kde.dolphin.desktop,applications:org.kde.konsole.desktop,applications:org.kde.kate.desktop"
systemctl --user start plasma-plasmashell.service
sleep 5
bash tests/s3.1/s3.1-verify-pinned.sh
```

The dock starts with three pinned launchers in a known order. Keep
Dolphin, Konsole and Kate open during the matrix where a running app is
needed (they are the multi-window group apps of rows I10–I14).

## Step 5 — the integration matrix

Every row combines features of TWO or more stages; each stage's own
behavior was accepted in its own kit, so a failure here is an
integration regression, not a per-stage retest.

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| I2 | Model representation | open/close Dolphin windows, launch and quit apps from the launcher | exactly one tile per application at all times: pinned slots hold the app (launcher or its running window/group), unpinned apps appear after the pinned section, no duplicate tiles, no stale/blank tiles after close; the running dot / group badge / startup spinner each match the real state (S3.1+S3.2 integration) |
| I3 | Startup not duplicated | left-click a pinned launcher and, while its spinner shows, click it again rapidly | one application instance starts (the startup no-op); the tile settles into its pinned slot as the running app (launchInPlace — the launcher row never reappears beside its window) |
| I4 | Group cycle + menu on the same tile | open 3 Kate windows; left-click the Kate group repeatedly, then right-click it | left clicks cycle the group's windows (MRU first, then wrap-around order); the right click opens the group menu — the Windows section lists all 3 windows with distinguishable labels; the S3.3 gestures still work after menu closes (S3.3+S3.4+S3.5 integration) |
| I5 | Menu actions do not disturb order | from I4's menu, `Activate:` one specific window; then reopen and `Close:` one specific window | exactly that window is raised / closed; the group badge count drops to 2; the pinned order and all other windows are untouched |
| I6 | Pin from a group; group survives unpin | with a 2-window Kate group not pinned: right-click → `Pin to Dock`; then right-click → `Remove from Dock` | pinning a GROUP pins the application (one tile keeps its windows at the pinned slot); unpinning removes only the launcher — both windows keep running after the pinned section (S3.4+S3.5 integration) |
| I7 | Reorder with running apps present | with the 3 seeded pins (some running, some not): `Move earlier` / `Move later` each pinned app | every move stays inside the pinned section, boundaries hold (first has no `Move earlier`, last has no `Move later`), running windows of pinned apps MOVE WITH their slot, unpinned running apps are never offered reordering |
| I8 | Persistence of everything | after I7's moves: restart plasmashell | the same pinned set, the same order, restored into the model (S3.1 persistence end-to-end through the S3.4 reorder path) |
| I9 | Close-all vs. neighbors | with a 2-window Dolphin group on one pin and Konsole running next to it: `Close All Windows` → confirm | exactly the Dolphin windows receive a close request; the Konsole window and every other app are untouched; canceling the confirmation closes nothing (S3.5 scoping over a real multi-app scene) |
| I10 | Menu survives nothing stale | open a group's menu, then (second window) close one of its windows by its own title-bar close button | the menu closes itself immediately (structural change); reopening lists the current windows only |
| I11 | Middle/Shift gestures vs. menus | middle-click a pinned launcher (new instance); Shift+left-click a running app | each requests exactly one new instance; neither opens a menu, and right-click still opens the menu afterwards (button separation end-to-end) |
| I12 | Interaction event isolation | click rapidly (left/middle/right mixed) on different tiles, including during an application launch and during a menu close | each gesture acts at most once, on its own tile only; no double-launch, no focus fights, no QML errors in the journal (I1's grep) |
| I13 | Model churn under an open menu | open ANY dock item's menu, then open/close a window of ANOTHER application while the menu stays open | the menu closes (the model guard reacts to every structural change, not just the right-clicked app's) |
| I14 | Repeated menu lifecycle | open/close the same item's menu 10+ times | every open behaves identically; no visible lag growth; see row P5 for the memory check (menu objects are destroyed on close — nothing accumulates) |
| I15 | Geometry under churn | while apps launch/quit and the group forms/breaks (I2–I9), watch the dock | the panel length always fits its content exactly (content-driven width); the dock stays centered and floating; the rounded background and tile sizes never glitch; with the model empty (unpin everything, close everything) the small empty-state capsule shows |

## Step 6 — the S2 geometry regression sweep (with real content)

The accepted S2 properties, re-checked against model-driven content
(the per-stage kits' regression rows, consolidated):

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| G1 | Centering | look at the dock at any point of the matrix | horizontally centered, floating (gap to the screen edge), own rounded translucent background — unchanged from the accepted S2 |
| G2 | Content-driven width | seed 1, then 3, then 5+ pins (steps 4–5); open/close apps | the panel width equals the tiles' total width + margins at every count — no overflow, no truncation, no fixed-length leftovers; empty model → the small capsule with the hint text, never a sliver |
| G3 | Tile size vs. thickness | change the panel thickness via the S2 kit (`tests/s2/s2-configure-geometry.sh`), e.g. 48 and 64 | the tiles adapt (clamped to the 48px cap) exactly as in accepted S2; indicators stay inside the capsule; nothing clips at either thickness |
| G4 | One tile per row | any state of the matrix | one tile per model row — groups render ONE tile with a badge (never N tiles); a pinned running app renders ONE tile at its slot (launcher row hidden) |

## Step 7 — performance measurement (CPU / RAM)

The repeatable procedure (the numbers land in `tests/s3.6/results/`).
It measures the INCREMENTAL cost of AeroDock inside plasmashell against
the same session's baseline — never absolutes in isolation.

```bash
sudo pacman -S --needed sysstat
mkdir -p tests/s3.6/results
```

Fix the scene first (same wallpaper, default effects, single screen if
that is the permanent setup, notifications quieted). Then, for every
state below: apply the state, wait **5 minutes** to settle, run the
sampling block, and record the raw files.

| State | Configuration |
| --- | --- |
| A. Baseline | AeroDock panel removed (the containment is gone from `appletsrc` — note: only for this measurement; re-add afterwards), stock panels as-is |
| B. Dock idle | the AeroDock panel with the 3 seeded pins, no windows beyond the desktop shell |
| C. Realistic | 3 pins + 6–8 running windows across 2 grouped apps and 2–3 singles |
| D. Post-interaction | state C after performing step 7's interaction block |

```bash
# one sampling block (5 min idle, 5s samples, both shell processes).
# ONE timestamp for the whole block: two separate $(date) calls could
# straddle a minute boundary and write the two parts into two files.
ts=$(date +%H%M%S); out="tests/s3.6/results/state-$ts.txt"
pidstat -u -r -p $(pidof plasmashell),$(pidof kwin_wayland) 5 60 > "$out"
grep -E 'Rss|Pss' /proc/$(pidof plasmashell)/smaps_rollup >> "$out"
```

The interaction block for state D (while a second `pidstat 1 120` runs):

1. open and close 10–20 application windows over ~1 minute;
2. perform ~50 left clicks (activate/minimize/restore, groups included);
3. 10 middle clicks (new instance) on apps where that is acceptable;
4. open/close the context menu 10–20 times, including the grouped
   window list and one close-all confirmation;
5. stop interacting and let the system settle for 5 minutes, then take
   the final sample.

| # | Row | Expected |
| --- | --- | --- |
| P1 | Idle CPU delta (B vs A) | no measurable delta at pidstat's 0.1% resolution — a persistent delta means a binding loop or hidden timer (a defect, not a resource reality) |
| P2 | Model cost (C vs B) | a small, stable RSS/PSS delta (the delegates and the model chain are shared/static where Plasma allows; ~tens of KB per tile is the expected order of magnitude) |
| P3 | Burst behavior (during D's block) | CPU spikes only while interacting; nothing sustained after the block ends |
| P4 | Post-interaction settle (D final vs C) | RSS returns to the C level ± delegate differences; a CONTINUOUSLY growing RSS across repeated D cycles is a leak — record and report it |
| P5 | Menu/menu-object memory | no growth trend across the I14 open/close repetitions (destroy-on-Closed releases the menu and its dynamic entries) |
| P6 | Journal over the whole run | zero AeroDock QML errors/warnings (I1's grep, repeated after the last sample) |

Repeat the whole A→D cycle twice and report medians. Attach the raw
`results/` files to the S3 acceptance record (`tests/s3.6/results/`,
git-ignored like the S1/S2 result folders — commit summaries, not raw
samples, if you prefer a small history).

## Step 8 — record the results

Record each row's status (PASS / FAIL / NOT TESTED) with the state
number of the performance samples in `tests/s3.6/results/results.md`.
`S3.6_REPORT.md` § B carries the consolidated matrix; the stage verdict
becomes PASSED only when every I/G/P row is PASS (or its failure is a
documented, accepted limitation in § I of the report).

## Rollback

No artifact of this kit modifies anything beyond the AeroDock
containment's own config group and the (backed-up-first) seed of its
`[Pinned]` list. To restore: re-apply your pre-test pin list with
`tests/s3.1/s3.1-seed-pinned.sh` (or the backup it printed), and re-add
the AeroDock panel if you removed it for state A of step 7.
