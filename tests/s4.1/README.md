# AeroDock — S4.1 runtime kit (native panel integration & responsive geometry)

This kit validates stage S4.1: the dock's responsive geometry (the
content-driven width that grows with every app, the icon shrink when
the panel is short, the soft 16 px floor, the never-overflow
guarantee, the empty capsule, both orientations) and AeroDock's full
integration with the NATIVE Plasma panel settings — Plasma manages
the panel (thickness, edge, alignment, Fit/Custom length, floating,
visibility, offset), AeroDock manages only its content and
appearance. No row of this kit needs an AeroDock-side setting for any
Plasma-owned dimension: if a row seems to need one, that is a defect.

## 0. Stage status banner — READ FIRST (2026-12-18)

**The stage is IMPLEMENTED.** The responsive ladder is landed in
`panel/org.aerodock.panel/contents/ui/main.qml` (branch
`feature/aerodock-s4-1-responsive-geometry`, one commit on top of
`main @ 885a134`), the validator carries the S4.1 section, and the
ladder in the product is equality-proven against the oracle.

The S3 entry gate (S3.6 § G.5 re-verification — see the gated edition
of `S4.1_REPORT.md` § 2) was found **unconfirmed in the repository**;
the user's go-ahead for the implementation was given with the delivery
instruction of 2026-12-18. The gate is therefore NOT assumed closed:
row **R0 below is the first row of the run** — it is byte-identical
to the S3.6 § G.5 command, and it doubles as the S4.1 install smoke
test (upgrade → restart → journal grep → zero AeroDock lines). A green
R0 closes the S3.6 gate and the S4.1 smoke test in one run.

* All GEOMETRY rows (W1–W4, W6b, W7) are now executable against the
  implemented tree.
* The rows independent of the geometry change (W8–W12) run as
  before.
* W5–W6b (the native-settings matrix) close formally on the
  implemented tree.

What the static side verifies (runs anywhere Python 3 and Node.js
≥ 18 are installed — executed in the authoring environment, recorded
in `S4.1_REPORT.md` § E):

```bash
python3 tests/validate.py                     # the single static suite
                                              # (the S4.1 section included)
python3 tests/s4.1/oracle_geometry.py          # the responsive-geometry
                                              # reference oracle: 1,075,251
                                              # property checks (P1–P9,
                                              # E1/E2) — PASS
node --test tests/s4.1/ladder-equality.mjs    # the shipped QML ladder vs
                                              # the oracle: 391 value +
                                              # 109 guard cases, ALL EQUAL
                                              # (the gated SKIP is gone)
```

Statuses used below: **PASS** (verified, with evidence), **FAIL**
(verified broken), **NOT TESTED** (not yet executed),
**USER CONFIRMATION** (decided by one command/observation on the
user's side). **Do not mark any row PASS before it has actually been
observed on the target machine.**

## Step 0 — read first (safety)

* Every mutating script of this kit backs up both Plasma config files
  FIRST by reusing `tests/s1/s1-backup-config.sh` (timestamped, never
  overwrites an existing backup).
* Every script is guarded: it touches only `org.aerodock.panel`
  containments (or the probe id `org.aerodock.panel.probe`, which
  exists only in a scratch build outside the product tree), refuses
  ambiguous states, and removes nothing on its own.
* Several rows ask you to move panels / change thickness / toggle
  floating in the NATIVE edit mode. Nothing here writes PanelView-owned
  state from QML or from kit scripts beyond the documented,
  project-verified scripting values used since S2.
* `systemctl --user restart plasma-plasmashell.service` (the
  restart-persistence rows) does not log you out and does not close
  your windows; the shell returns within seconds.

## Step 1 — record the environment (row W10)

```bash
plasmashell --version && kwin_wayland --version
pacman -Q plasma-workspace plasma-desktop kwin libplasma qt6-base qt6-declarative
echo "session: $XDG_SESSION_TYPE"; . /etc/os-release && echo "$PRETTY_NAME"
```

Record the output in `tests/s4.1/results/` — the geometry constants
(`Kirigami.Units.smallSpacing`-derived margins and spacing) are
theme-dependent, so the environment record is part of every geometry
observation.

## Step 2 — obtain the tree and run the static gates

The stage branch: `feature/aerodock-s4-1-responsive-geometry`, based
on the accepted `main` (S3 final @ `885a134`). Expected diff shape: only
`panel/org.aerodock.panel/contents/ui/main.qml`, `tests/validate.py`,
this kit, `.gitignore` (one results-dir line) and `S4.1_REPORT.md` —
nothing under `package/`, no other panel file, no C++, no new
dependencies.

```bash
python3 tests/validate.py
python3 tests/s4.1/oracle_geometry.py
node --test tests/s4.1/ladder-equality.mjs
```

## Step 3 — install the package (and close the S3.6 § G.5 gate — row R0)

```bash
kpackagetool6 --type Plasma/Applet --upgrade panel/org.aerodock.panel
systemctl --user restart plasma-plasmashell.service && sleep 5
journalctl --user -b -u plasma-plasmashell.service --since -5min \
  | grep -iE "aerodock|taskmanager|error|warn" \
  || echo "no AeroDock/taskmanager/QML errors"
```

The journal grep is byte-identical to the S3.6 § G.5 re-verification
command: **zero AeroDock lines expected** — a green R0 closes rows
I1/P6 of the S3 campaign together with the S4.1 smoke test. (If you
prefer to close G.5 on the S3 baseline package first, run the same
command against the baseline BEFORE the upgrade — see the gated
edition of S4.1_REPORT.md § 2.1.)

## Step 4 — the geometry matrix (W1–W4, W7)

All rows in this section need the implemented responsive geometry —
which is now in the tree. Use
the S3.1 seeder for a known pin count and add running apps to
grow `n`:

```bash
bash tests/s3.1/s3.1-seed-pinned.sh      # seed 1 / 3 / 5 / 10 pins
```

| Row | Scenario | Expectation |
| --- | --- | --- |
| W1 | width tracks content at 1 / 3 / 5 / 10 items | the window length grows by exactly one tile + one gap per item; the S2 G1/G2 semantics preserved |
| W2 | fill the screen width with items | tiles shrink smoothly; spacing and margins stay balanced; the dock stays centered; nothing is clipped |
| W3 | shrink below the soft floor | tiles DO shrink below 16 px when needed (a signal only, never a block); at extreme n the fixed spacing compresses uniformly (still equal gaps); screen overflow NEVER happens |
| W4 | empty model → capsule; first item added | a small text-less capsule (≈ 128 px candidate, D3) with the S3 surface; adding the first item resizes the dock in one step; no startup flicker |
| W7 | vertical edge (left or right) | the panel axis transposes: the tiles stack as a column sized by the transposed ladder; no clipping (render-correct; visual polish is D11/S4.3) |

Extreme-count recipe for W3: seed 10 pins and keep middle-clicking
for new instances, or temporarily shrink a Custom-length panel until
tiles pass 16 px. Record the counts where tiles cross 16 px and 8 px.

## Step 5 — the native settings matrix (W5–W6b)

Everything in this section is done with NATIVE controls only (edit
mode / panel toolbar). After each change the dock must behave
natively — and AeroDock must still render correctly.

| Row | Native action | Expectation |
| --- | --- | --- |
| W5 | thickness drag to 48 / 64 / 96 (and back) | `tileEdge` adapts (tiles grow toward the 48 px cap, shrink when thinner); nothing clips; the request stays within the screen |
| W5b | move the panel to each of the four screen edges | horizontal edges keep the row; vertical edges transpose to a column (W7); no restart needed |
| W5c | alignment left / center / right | native positioning governs; the dock content stays centered in its capsule |
| W5d | floating on / off | the native edge gap changes; the dock renders correctly either way |
| W5e | visibility modes (always visible / auto-hide / dodge / windows-can-cover) | native behavior unchanged; the dock never draws its own hiding logic |
| W6 | length mode `fit` (the AeroDock default) | the window hugs the content exactly (W1); offset is forced to 0 natively |
| W6b | length mode `Custom`: shorten the window below the content request | tiles shrink to divide the provided length (never overflow); lengthen it → the dock keeps its content size and native alignment governs the extra space; switch back to `fit` → exact content sizing returns (idempotency); with `Custom` + non-center alignment the native offset works |
| W6c | restart plasmashell after each change | everything above persists (`plasmashellrc`) |

**Constraint pin for the implementation:** none of the rows above may
require, expose or hint at an AeroDock-side setting for any
Plasma-owned dimension (validator section S4.1 pins this statically).

## Step 6 — virtual desktops (W8) — runnable now

Switch desktops with the native shortcuts (Meta+Ctrl+←/→ by
default): the dock is present on every virtual desktop (native panel
layer behavior; record as observed).

## Step 7 — multi-monitor (W9) — runnable now

```bash
bash tests/s4.1/s4.1-create-multi-screen.sh
```

One `org.aerodock.panel` instance per screen (the S4.0 research § 4.9
option-1 approach; idempotent — re-running re-asserts the S2
geometry instead of duplicating). Verify:

* exactly one dock per screen, native geometry per screen;
* each instance has its OWN pinned list (one KConfig `[Pinned]` group
  per containment) — seed and verify each instance separately with
  `tests/s3.1/s3.1-seed-pinned.sh` / `s3.1-verify-pinned.sh`;
* the read-only inspector cross-checks the per-instance pin groups
  straight from the applets config:
  `bash tests/s4.1/s4.1-multiscreen.sh`
* no shared TasksModel, no cross-instance coupling (by architecture);
* per-instance removal stays guarded: `tests/s1/s1-remove-test-panel.sh <id>`.

## Step 8 — Clone Panel probe (W11) — runnable now

1. `bash tests/s1/s1-inspect-panels.sh` (or the s1 kit's inspect JS)
   — record the pre-clone panel list.
2. Enter edit mode → toolbar of the AeroDock panel → "Clone Panel"
   (or the desktop context menu's Add Panels → Clone).
3. Observe: does the cloned panel contain a working AeroDock? (The
   clone is created as an `org.kde.panel` containment with the source
   config copied over — the live session may show a stock panel until
   a restart.)
4. Record `WORKS` / `BROKEN` + observations in
   `tests/s4.1/results/`. If broken, the limitation is documented (the
   native path "Add Panels → AeroDock" per screen remains); AeroDock
   does NOT build its own clone implementation.

## Step 9 — config-dialog probe (W12) — runnable now

```bash
bash tests/s4.1/s4.1-probe-config-dialog.sh        # build + install +
                                                    # create the probe
bash tests/s4.1/s4.1-probe-config-dialog.sh --remove-teardown
```

The probe builds a SCRATCH copy of the product package under the id
`org.aerodock.panel.probe` (temp dir, never the product tree) with
one dummy KConfig XT key and a stub `configGeneral.qml`, then asks
whether that page is reachable from the panel's native config
dialog. Record REACHABLE / NOT REACHABLE / BROKEN — this decides how
S4.6 (user settings) must open its pages.

## Step 10 — record the results

Record each row's status (PASS / FAIL / NOT TESTED) with the observed
values (item counts, thickness, screen size, theme
smallSpacing-derived margins) in `tests/s4.1/results/results.md`.
Raw output belongs in the same folder (git-ignored; the
implementation adds `tests/s4.1/results/` to `.gitignore`).

## Rollback

* No kit step removes panels on its own; remove test panels with
  `tests/s1/s1-remove-test-panel.sh <id>` (guarded by containment
  plugin).
* The config backups made by every mutating script
  (`~/.config/aerodock-backup-*` per the S1 convention) restore the
  exact pre-test Plasma configuration:
  ```bash
  cp -a <backup>/plasmashellrc ~/.config/
  cp -a <backup>/plasma-org.kde.plasma.desktop-appletsrc ~/.config/
  systemctl --user restart plasma-plasmashell.service
  ```
* The probe scratch package is fully removable via
  `s4.1-probe-config-dialog.sh --remove-teardown` (panel + package).
* The product package itself rolls back with
  `kpackagetool6 --type Plasma/Applet --upgrade` of the previous
  stage's package (the S3 baseline), plus the same shell restart.
