# AeroDock — S3.2 runtime test kit (application icons & visual state indicators)

This kit verifies the **S3.2** contract on the target Manjaro KDE Plasma 6.8
Wayland machine:

- the Panel containment loads the S3.2 UI (the `TaskIcon` delegate) without
  QML errors;
- real, themed application icons from the model's `decoration` role replace
  the S2 placeholder tiles — for pinned launchers and for running
  applications alike;
- the visual state indicators (running dot, active highlight, minimized
  dimming, attention bar, group badge, lazy startup spinner) correspond to
  the actual model states;
- the dynamic panel width follows the real task count, at every panel
  thickness (the S2 chain, re-exercised with real content);
- the accepted S2 geometry and the S3.1 pinned-launcher persistence remain
  intact.

Statuses used below: **PASS** (verified, with evidence), **FAIL** (verified
broken), **NOT TESTED** (not yet executed), **USER CONFIRMATION** (decided by
one command/observation on the user's side).

Nothing in this kit is executed automatically by the repository; every step
below is a manual, copy-paste command. **Do not mark any row PASS before it
has actually been observed on the target machine.**

## Step 0 — read first (safety)

- The procedure never deletes your panel, never resets Plasma configuration
  and never touches other task managers' pins. The only mutating helpers it
  reuses are the existing kits: `tests/s2/s2-configure-geometry.sh`
  (re-applies the accepted S2 geometry to the AeroDock panel only, by type,
  after backing up both Plasma config files) and
  `tests/s3.1/s3.1-seed-pinned.sh` (writes ONLY the AeroDock containment's
  own `[Pinned]` group, verifies the containment plugin first, refuses
  non-`applications:` values and backs up both config files first).
- **Two steps restart plasmashell** (`systemctl --user restart
  plasma-plasmashell.service`) and the pin-seeding steps ask you to
  stop/start it. A user-level service restart does **not** log you out and
  does **not** close your windows; the shell returns within seconds. Run
  these steps only when you approve.
- The icons are deliberately **non-interactive** in S3.2: clicking a tile
  does nothing (launching, activation and menus are S3.3+). "Click does
  nothing" is expected behavior, not a defect.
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

## Step 2 — obtain the S3.2 tree and run the static checks

If your origin has the branch:

```bash
git fetch origin
git checkout feature/aerodock-s3-2-task-icons
git log --oneline -3            # expect: based on main @ 3025470 (S3.1)
git diff main...HEAD --stat     # expect: only panel/org.aerodock.panel/contents/
                                # + tests/validate.py + tests/s3.2/README.md
                                # + S3.2_REPORT.md — nothing under package/
```

Otherwise unpack the delivered S3.2 archive over a clean checkout of `main`
(S3.1 state) — or copy its changed files by hand — and verify the same
`git diff` shape.

Then the static gate (both cases):

```bash
python3 tests/validate.py       # expect: ALL checks green, including the new
                                # S3.2 section (the two narrowly amended
                                # checks are S1-04 and S2-02 — see the dated
                                # comments in validate.py and S3.2_REPORT.md §F)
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
| R1 | The PanelView loads without QML errors | look at the dock + the journal command above | the dock renders; with no pins and no windows it shows the small **empty-state hint capsule** ("AeroDock is empty — launch an app to see it here"); zero AeroDock lines in the grep |

## Step 5 — real icons: pinned and running (rows R2–R4)

Seed two pins (plasmashell stopped for seeding — see step 0):

```bash
systemctl --user stop plasma-plasmashell.service
bash tests/s3.1/s3.1-seed-pinned.sh \
  "applications:org.kde.dolphin.desktop,applications:org.kde.konsole.desktop"
systemctl --user start plasma-plasmashell.service
sleep 5
```

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R2 | Real application icons appear | look at the dock | each model row renders as its **themed application icon** (Dolphin's folder icon, Konsole's terminal icon) — no placeholder circles anywhere; icons scale with the panel thickness and keep their aspect ratio |
| R3 | Pinned launchers are displayed | after the seeded start, both apps closed | two icon tiles at the **front** of the row, no running dot under them (they are launchers, not windows) |
| R4 | Running applications are displayed correctly | launch Dolphin from the app launcher (NOT from the dock — it is non-interactive in S3.2) | a Dolphin tile appears with its themed icon **and a running dot**; with a pin seeded, the pinned Dolphin tile stays at its slot and becomes the running tile (launchInPlace — still exactly one tile per app); closing Dolphin removes the running state again |

## Step 6 — state indicators (rows R5–R8)

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R5 | State indicators correspond to the model states | work through the rows below (each indicator in its own row) | every indicator is present exactly when its state is true and absent otherwise |
| R6 | Active application distinguished correctly | click a window's title bar (not the dock) to focus one of the running apps; then focus another app's window | the focused app's tile shows the **subtle themed highlight** behind its icon; the previously active tile loses it |
| R7a | Minimized state represented | minimize one running window (title bar or Meta+M) | that tile's **icon dims to ~55 %** while its running dot stays; restoring the window returns full opacity |
| R7b | Attention state represented | trigger a demand-attention event in an unfocused app (e.g. a messenger notification, or a terminal bell in a background Konsole: `sleep 10; printf '\a'` and focus another window) | the demanding tile's running dot **widens into a short bar in the attention color**; static — no blinking; clears when the window is focused |
| R8 | Grouped entries not broken/misleading | open 2–3 windows of the same app (e.g. two Dolphin windows) | exactly **one tile** for the app, with a small **count badge** (top-right) showing the window count, **plus** the running dot (group rows report window state through their first child); no badge on single-window or launcher tiles; closing windows down to one removes the badge again |

Startup spinner (part of R5): launch a slow cold-start application (e.g.
LibreOffice) from the app launcher while watching the dock — during the
startup phase the row shows the **busy spinner**; it disappears the moment
the window appears and the dot takes over.

If you cannot trigger a demand-attention event reliably, mark R7b NOT
TESTED (the binding is `IsDemandingAttention`, verified statically) and
note what you tried.

## Step 7 — dynamic width and geometry regression (rows R9–R10)

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R9 | Dynamic width with real icons | open/close several applications | the panel length grows/shrinks smoothly with the tile count — the unchanged `dockRow.implicitWidth → Layout.preferredWidth` chain, now exercised by real content; with everything closed and no pins, the dock collapses to the small hint capsule; with the seeded pins only, it stays at exactly the pinned tiles' width |
| R10 | S2 appearance/geometry intact | compare with the accepted S2 look; optionally re-apply and vary the kit geometry | rounded translucent background (#1b1d24, 78 %, radius 16), centered content, floating position, own-background (system panel background off); adaptive tiles at every thickness — nothing sticks out of the capsule |

```bash
bash tests/s2/s2-configure-geometry.sh          # re-applies the S2 kit geometry
# optional thickness sweep (height 48 vs 64): edit the `height` value in
# tests/s2/js/s2-configure-geometry.js or use the S2 kit as delivered and
# observe the tiles/icon size adapt — the icon size follows tileEdge, which
# follows the panel thickness axis.
```

## Step 8 — persistence regression (row R11)

```bash
systemctl --user restart plasma-plasmashell.service
sleep 5
bash tests/s3.1/s3.1-verify-pinned.sh
journalctl --user -b -u plasma-plasmashell.service --since -5min \
  | grep -iE "aerodock|error|warn" || echo "no AeroDock/QML errors"
```

| # | Row | Expected |
| --- | --- | --- |
| R11 | S3.1 pinned-launcher persistence still works | the same seeded list is printed before and after the restart; the same pinned tiles appear at the front of the dock; nothing was erased by the S3.2 delegate swap |

## Step 9 — performance spot check (row R12)

```bash
# let the session settle for ~30 s with the dock populated, then sample:
for i in 1 2 3; do ps -o %cpu=,rss=,etime= -C plasmashell; sleep 5; done
```

| # | Row | Expected |
| --- | --- | --- |
| R12 | CPU/RAM shows no meaningful regression | idle plasmashell CPU% and RSS in the same range as the S3.1 state on the same machine (S3.2 adds no models, no timers and no polling — only delegate visuals and their bindings); record the numbers. The structured benchmark belongs to S3.6 (plan § 13) |

## Step 10 — record results; cleanup and rollback

Record the matrix (R1–R12) results wherever you prefer — the recommended
path is `tests/s3.2/results.md` (untracked; commit it only if you want it in
history). Cleanup of the test pins:

```bash
systemctl --user stop plasma-plasmashell.service
bash tests/s3.1/s3.1-seed-pinned.sh --clear
systemctl --user start plasma-plasmashell.service
```

Rollback paths:

- code only, keeping the kit and report:
  `git checkout main -- panel/org.aerodock.panel/contents/ui/` then re-run
  step 3;
- the whole stage: `git checkout main` (the branch remains for review);
- remove the branch after review:
  `git branch -D feature/aerodock-s3-2-task-icons` (and, if it exists on
  your origin, `git push origin --delete feature/aerodock-s3-2-task-icons`).

## Map: rows → the S3.2 brief's runtime checks

| Brief requirement | Row |
| --- | --- |
| 1. The PanelView loads without QML errors | R1 |
| 2. Real application icons appear | R2 |
| 3. Pinned launchers are displayed | R3 |
| 4. Running applications are displayed correctly | R4 |
| 5. State indicators correspond to actual model states | R5 (+R6–R8, startup spinner) |
| 6. The active application is distinguished correctly | R6 |
| 7. Minimized and attention states represented correctly | R7a, R7b |
| 8. Grouped entries do not produce broken or misleading indicators | R8 |
| 9. Dynamic width works with different numbers of real icons | R9 |
| 10. The S2 background, centering, floating position and adaptive geometry remain intact | R10 |
| 11. Pinned launcher persistence from S3.1 still works | R11 |
| 12. CPU/RAM usage does not show a meaningful regression | R12 |
