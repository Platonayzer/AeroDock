# AeroDock — S3.5 runtime test kit (grouped windows & window-list menu)

This kit verifies the **S3.5** contract on the target Manjaro KDE Plasma 6.8
Wayland machine:

- the Panel containment loads the S3.5 UI without QML errors;
- a **single running window** gets **`Activate Window`** / **`Close Window`**
  in its right-click menu — and a pinned, not-running launcher gets **no
  window action at all**;
- a **grouped application** (2+ windows) lists **every child window** in its
  right-click menu (title-labelled, distinguishable), each with its own
  **activate** and **close** action;
- activating a listed window raises exactly that window; closing a listed
  window asks **only that window** to close (a normal close — no process is
  ever terminated, no other application's window is ever touched);
- **`Close All Windows`** asks exactly the selected group's windows to
  close, and only behind a **confirmation submenu** whose Cancel sends
  nothing;
- **model changes while the menu is open** (a child closes, a new window
  appears, a group falls apart) can never cause a stale action on the wrong
  window (the menu closes on structural changes; every action re-resolves
  its target by the transient window id at click time);
- unpinning a running application keeps its windows running; the S3.4
  reorder and persistence behavior is unchanged;
- the menu closes cleanly (no objects accumulate over repeated open/close);
- the S3.3 interactions, the S3.2 indicators and the S2 geometry remain
  intact.

Statuses used below: **PASS** (verified, with evidence), **FAIL** (verified
broken), **NOT TESTED** (not yet executed), **USER CONFIRMATION** (decided by
one command/observation on the user's side).

Nothing in this kit is executed automatically by the repository; every step
below is a manual, copy-paste command. **Do not mark any row PASS before it
has actually been observed on the target machine.**

## Step 0 — read first (safety)

- **This stage's rows close real windows** (rows R3, R6, R7): use disposable
  windows for them — editor windows with scratch content, file manager
  windows on throw-away folders — and save your work first. A window close
  is always the **normal, native close request** (`TasksModel::requestClose`
  → the Wayland window model's `close()`): nothing ever terminates a
  process by force, and no OTHER application's window is ever addressed.
- The procedure never deletes your panel, never resets Plasma configuration
  and never closes your windows by itself. The only mutating helpers it
  reuses are the existing kits: `tests/s2/s2-configure-geometry.sh` (only if
  you want to re-apply the accepted geometry first) and
  `tests/s3.1/s3.1-seed-pinned.sh` (writes ONLY the AeroDock containment's
  own `[Pinned]` group, verifies the containment plugin first, refuses
  non-`applications:` values and backs up both config files first — used
  here to create the pinned, not-running launcher for row R12 and a known
  order for row R14).
- **Several steps restart plasmashell** (`systemctl --user restart
  plasma-plasmashell.service`) and the seeding step asks you to stop/start
  it. A user-level service restart does **not** log you out and does **not**
  close your windows; the shell returns within seconds. Run these steps
  only when you approve.
- Suggested test applications: `dolphin` (multi-window via `Ctrl+N`) and any
  second running app such as System Settings — adapt the concrete apps to
  what is installed.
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

## Step 2 — obtain the S3.5 tree and run the static checks

If your origin has the branch:

```bash
git fetch origin
git checkout feature/aerodock-s3-5-group-window-menu
git log --oneline -3            # expect: based on the branch that carries the
                                # accepted S3.4 work (feature/aerodock-s3-4-
                                # context-menu / feature/aerodock-s3-3-
                                # task-interactions / main @ 97f3d2f)
git diff main...HEAD --stat     # expect: only panel/org.aerodock.panel/
                                # contents/ + tests/validate.py +
                                # tests/s3.3/ + tests/s3.4/ + tests/s3.5/ +
                                # the S3.3–S3.5 reports — nothing under
                                # package/
```

Otherwise unpack the delivered S3.5 archive over a clean checkout of the
S3.4 state — or copy its changed files by hand — and verify the same
`git diff` shape.

Then the static gate (both cases):

```bash
python3 tests/validate.py       # expect: ALL checks green, including the new
                                # S3.5 section (the narrowly amended checks
                                # are S3.3-05 and S3.3-08 — dated comments
                                # in validate.py, and S3.5_REPORT.md § G)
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
| — | The containment loads the S3.5 UI | the dock renders exactly as in S3.4 (no visual change: the window entries exist only inside the on-demand menu); zero AeroDock lines in the grep above |

## Step 5 — seed a known pinned order (for rows R12–R14)

```bash
systemctl --user stop plasma-plasmashell.service
bash tests/s3.1/s3.1-seed-pinned.sh \
  "applications:org.kde.dolphin.desktop,applications:org.kde.konsole.desktop,applications:org.kde.kate.desktop"
systemctl --user start plasma-plasmashell.service
sleep 5
bash tests/s3.1/s3.1-verify-pinned.sh
```

The dock now shows three pinned launchers in the order Dolphin, Konsole,
Kate (nothing running yet) — Dolphin's launcher is the "pinned but not
running" app of row R12.

## Step 6 — a single running window (rows R1–R3)

Launch exactly one System Settings window (an unpinned, running app — no
group tile).

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R1 | Right-click an application with one running window | right-click the System Settings tile | the menu offers **`Activate Window`** and **`Close Window`** above the S3.4 launcher entries (separated by a rule) plus `Pin to Dock`; no window list, no `Close All Windows` (that is the grouped form) |
| R2 | Select `Activate Window` | first focus another window, then menu → `Activate Window` | the System Settings window becomes active and is raised (minimized case: it is restored first); nothing else changes |
| R3 | Select `Close Window` | menu → `Close Window` on the System Settings tile | the menu closes; **exactly that window** is asked to close (normal close — the window's own "unsaved changes" prompts, if any, appear); no other application's window is affected; the tile updates (unpinned → disappears from the dock) |

## Step 7 — a grouped application (rows R4–R6)

Open **three** Dolphin windows (e.g. three folders) so its tile becomes the
group tile (badge "3", S3.2).

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R4 | Right-click an application with multiple windows | right-click the Dolphin group tile | the menu lists **each child window** — a `Windows` section with one **`Activate: <window title>`** and one **`Close: <window title>`** pair per window (titles live; empty or identical titles get positional/`Minimized` markers) — plus `Close All Windows` and the S3.4 launcher entries of the group's application |
| R5 | Select a specific child window | click `Activate: <title of window 2>` | exactly **that** window becomes active and raised; the other two stay as they were |
| R6 | Close one child window | click `Close: <title of window 3>` | the menu closes; **only that window** is asked to close; the other two remain open; the badge drops to 2 |

## Step 8 — Close All Windows and its confirmation (rows R7–R8)

Keep the two remaining Dolphin windows from step 7.

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R7 | Close all windows | right-click the group tile → `Close All Windows` → a submenu opens with the question (**"Close all 2 windows of Dolphin?"**) → `Yes, close all windows` | the submenu and menu close; **exactly the group's windows** receive close requests (both Dolphin windows close — normal close dialogs honored if any); no other application's window is affected; the pinned Dolphin launcher, if seeded, remains pinned and returns to its plain launcher state |
| R8 | Cancel the close-all confirmation | repeat with fresh windows: open the group menu → `Close All Windows` → in the submenu click `Cancel` (or close the submenu/menu with Esc) | the menu closes; **no close request is sent** — every window stays exactly as it was |

## Step 9 — model changes while the menu is open (rows R9–R11)

Open three fresh Dolphin windows again.

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R9 | A child window closes while the menu is open | right-click the group tile, leave the menu open, close ONE window from its own title bar (or `Ctrl+W`), then — if the menu is still open — click that window's entries | the menu **closes itself** on the structural model change (the model guard); if any entry was clicked in the same instant before the guard fired, nothing wrong happens: the vanished window's actions resolve to a safe no-op — **no other window is ever activated or closed by a stale entry** |
| R10 | A new child window appears while the menu is open | right-click the group tile, leave the menu open, open a new window of the same app (e.g. `Ctrl+N` inside Dolphin) | the menu **closes itself** on the structural model change (never a stale list); re-opening it lists the current windows including the new one — the menu always reflects the current model state at open time |
| R11 | A group becomes a single-window entry | open a group menu (2+ windows) and close windows from outside the menu until only one remains, then re-open the menu on the tile | the menu closes on the change (same guard), and the re-opened menu shows the **single-window form** (`Activate Window` / `Close Window` — no `Windows` section, no `Close All Windows`); no stale group actions are offered |

## Step 10 — launchers and unpinning (rows R12–R13)

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R12 | An application is pinned but not running | right-click the seeded, not-running Dolphin launcher tile | the menu shows **only the S3.4 launcher form** — `Remove from Dock`, `Move earlier/later` as applicable — and **NO window action at all** (no `Activate Window`, no `Close Window`, no window list) |
| R13 | Unpin a running application | launch Dolphin (running, pinned), right-click its tile → `Remove from Dock` | the launcher disappears from the pinned section; the **running windows are unaffected** (nothing closes); the tile moves after the pinned section as a plain running task; the S3.5 window actions still work on it after unpinning |

## Step 11 — the S3.4 reorder remains intact (row R14)

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| R14 | Reorder pinned launchers | re-seed the three pins (step 5) if needed; right-click the middle launcher → `Move earlier`, then `Move later` | exactly the S3.4 behavior: the pinned order changes, persists through `s3.1-verify-pinned.sh`, the boundary items offer no invalid direction, nothing in the running section moves |

## Step 12 — menu lifecycle and the accepted stages

| # | Row | Action | Expected |
| --- | --- | --- | --- |
| — | No QML errors appear | journal after each step | no AeroDock/QML errors or warnings (the command below) |
| — | Menu objects are released; no accumulation | open/close the group menu 10–20 times in a row (with its submenu) | the dock stays responsive; no visible menu remains; memory does not creep (the whole menu — dynamic entries included — destroys itself on `Status.Closed`) |
| — | Unrelated windows are never affected | watch the windows of OTHER applications during every close row | only the selected group's windows are ever addressed (identity is the transient window id captured at open time, re-resolved at click time) |
| — | Pinned-launcher persistence intact | `bash tests/s3.1/s3.1-verify-pinned.sh` | the pinned list and its order remain the S3.1/S3.4 state after all window actions (closing windows never touches the pin list) |
| — | S3.2/S3.3/S2 regressions | spot-check: left-click behaviors (launch/activate/minimize/restore/group cycle), middle-click new instance, icons, running dot, active highlight, minimized dimming, attention bar, group badge, adaptive tile size, dynamic dock width | everything behaves exactly as in the accepted stages |

```bash
journalctl --user -b -u plasma-plasmashell.service --since -10min \
  | grep -iE "aerodock|error|warn" || echo "no AeroDock/QML errors"
```

## Step 13 — performance spot check

```bash
# let the session settle for ~30 s with the dock populated, then sample:
for i in 1 2 3; do ps -o %cpu=,rss=,etime= -C plasmashell; sleep 5; done
```

| # | Row | Expected |
| --- | --- | --- |
| — | CPU/RAM shows no meaningful regression | idle plasmashell CPU% and RSS in the same range as the S3.4 state on the same machine (S3.5 adds zero idle-state objects: the window list is built once per menu open from dock-sized data and dies with the menu; every action is one synchronous id resolution at click time); record the numbers. The structured benchmark belongs to S3.6 (plan § 13) |

## Step 14 — record results; cleanup and rollback

Record the matrix (R1–R14) results wherever you prefer — the recommended
path is `tests/s3.5/results.md` (untracked; commit it only if you want it in
history). Cleanup of the test pins:

```bash
systemctl --user stop plasma-plasmashell.service
bash tests/s3.1/s3.1-seed-pinned.sh --clear
systemctl --user start plasma-plasmashell.service
```

Rollback paths:

- code only, keeping the kit and report:
  `git checkout feature/aerodock-s3-4-context-menu --
  panel/org.aerodock.panel/contents/` then re-run step 3;
- the whole stage: `git checkout feature/aerodock-s3-4-context-menu`
  (the branch remains for review);
- remove the branch after review:
  `git branch -D feature/aerodock-s3-5-group-window-menu` (and, if it exists
  on your origin, `git push origin --delete
  feature/aerodock-s3-5-group-window-menu`).

## Map: rows → the S3.5 brief's runtime checks (§ 11.2)

| Brief requirement (§ 11.2) | Row |
| --- | --- |
| Right-click an application with one running window → individual window actions appear | R1 |
| Select `Activate Window` → correct window becomes active | R2 |
| Select `Close Window` → only the selected window is asked to close | R3 |
| Right-click an application with multiple windows → each child window is listed | R4 |
| Select a specific child window → that window becomes active | R5 |
| Close one child window → other windows remain open | R6 |
| Close all windows → only windows in the selected group receive close requests | R7 |
| Cancel the close-all confirmation → no close requests are sent | R8 |
| A child window closes while the menu is open → no stale-index operation affects another window | R9 |
| A new child window appears while the menu is open → menu remains safe and reflects the current model state | R10 |
| A group becomes a single-window entry → menu updates or closes safely | R11 |
| An application is pinned but not running → no window-specific actions appear | R12 |
| Unpin a running application → running windows remain unaffected | R13 |
| Reorder pinned launchers → existing S3.4 behavior remains intact | R14 |
| No QML errors appear | every step's journal command (base row of step 4, step 12) |
| No unrelated windows are affected | step 12 (watched throughout the close rows) |
| Menu objects are released after closing; repeated open/close does not accumulate | step 12 |
| Pinned launcher persistence remains intact | step 12 (`s3.1-verify-pinned.sh`) |
| Dock geometry and S3.2 indicators remain intact | step 12 (with the S2 kit sweep) |
| S3.3 interaction behavior remains intact | step 12 |
