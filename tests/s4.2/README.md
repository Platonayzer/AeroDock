# AeroDock S4.2 kit — Liquid Glass Surface: visual acceptance & tuning

**[AERODOCK-S4.2]** — stage kit for the S4.2 deliverable (the layered
Liquid Glass surface, research § 4.3 Option A). This kit runs ON THE
TARGET MACHINE (Manjaro / Plasma 6 / Wayland); the authoring
environment has no Plasma session, so **every row below starts NOT
TESTED** and is closed only by running it here.

**Second edition (2026-12-23, the visual refinement).** The first
edition rendered as a framed panel — a 1 px outline, a second light
line 2 px inside, a floating 2 px highlight stripe near the top and
shadow steps strong enough to read as contours (the reported "triple
outline"). The refined surface is ONE coherent glass material:

- `contents/ui/GlassSurface.qml` (rewritten) — the four soft shadow
  rings (per-ring alphas so small the falloff reads as one halo), the
  single medium-dark translucent fill (`#272a30` @ 0.84, the measured
  reference tint), the five-wash vertical depth ramp (a darker band
  under the top edge brightening gently into the body — every step
  ΔL ≈ 2, below line-reading contrast), and the ONE 1 px lit rim
  exactly ON the top boundary (the single unified edge treatment).
  The outline rectangle, the inner-glow line and the highlight pill
  are GONE; every tuning value is still ONE named property (§ Tuning).
- `contents/ui/main.qml` — unchanged geometry: the same
  `GlassSurface { id: dockBackground; anchors.fill: parent }`
  instance, painted before the content; the S2 radius clamp and the
  whole S4.1 geometry chain are untouched.

What the stage still deliberately does NOT do: no compositor blur
(verified unavailable — `NoBackground` makes PanelView disable
blur-behind for this window; the translucency is the documented
fallback, NOT real blur), no texture layer (omitted with reasons —
see S4.2_VISUAL_REFINEMENT_REPORT.md), no settings/config keys, no
icon/indicator/menu changes.

Statuses: `PASS` / `FAIL` / `NOT TESTED` — record the result of every
row in `tests/s4.2/results/results.md` (git-ignored, same convention
as the S1–S4.1 kits).

---

## Step 0 — static gate (run BEFORE installing anything)

From the repository root:

```bash
python3 tests/validate.py          # expected: all checks pass, exit 0
node --test tests/s4.1/ladder-equality.mjs   # S4.1 regression (optional here)
```

If the validator fails, stop: the package in this tree is not the one
this kit describes.

## Step 1 — install / upgrade + smoke (row V0)

```bash
kpackagetool6 --type Plasma/Applet --upgrade panel/org.aerodock.panel \
  || kpackagetool6 --type Plasma/Applet --install panel/org.aerodock.panel
systemctl --user restart plasma-plasmashell.service && sleep 5
journalctl --user --since -2min | grep -i aerodock   # expected: no output
```

- **V0** install/upgrade + restart + journal clean. Expected: the dock
  renders as ONE coherent dark translucent glass capsule; icons
  unchanged; left / middle / right click all behave exactly as in
  S4.1 (the surface has no input handlers — if ANY interaction
  regressed, that is a FAIL, not a visual nit).

## Step 2 — the visual acceptance matrix (the plan's V-rows)

- **V1 — the refined material.** At each display scaling
  (100 % / 150 % / 200 % — System Settings → Display → Scale):
  the capsule reads as a single piece of dark glass — a subtly
  brighter body under a slightly darker band at the top edge, ONE
  thin lit line on the top boundary, a soft dark halo around the
  capsule, and NO other lines (no outline floating inside, no inner
  contour line, no horizontal stripe). Corners are cleanly rounded
  (no rectangular background sticking out, no seams, no clipping
  artifacts, crisp rendering at every radius).
- **V2 — wallpaper independence.** Set three very different wallpapers
  (very dark, mid-color, bright). The material stays the same (same
  tint, same rim, same halo); the wallpaper shows through subtly and
  its own brightness variations read as gentle depth. On a mid-tone
  wallpaper the dock must still be clearly separable (rim + darker
  top band + halo).
- **V3 — theme independence.** Switch Breeze Dark → Breeze Light → one
  third-party theme. The surface must look the same (fixed constants,
  no theme colors consumed). Only icon/indicator accents may follow
  the theme (that is S3.2 behavior, not the surface).
- **V4 — native shadow coexistence.** Look at the gap between the
  capsule and the screen edge (the native 8 px floating gap): our own
  soft rings paint there; the theme's native window shadow
  (PanelShadows, attached regardless of backgroundHints) may also
  appear. Judge: `COMPLEMENTARY` (one soft shadow total) or `DOUBLE`
  (two visible dark bands). If DOUBLE: record it and decide the
  mitigation (accept / lower `shadowAlpha*` — see Tuning).
- **V5 — the empty capsule + first item.** Unpin everything and close
  all windows: a small text-free glass capsule (the S4.1 D3 geometry)
  with the SAME surface. Launch one application: the capsule grows to
  the one-item dock with no flash and no visual pop.
- **V6 — user visual sign-off on the tuned set.** After any tuning
  rounds (§ Tuning below), confirm the final look is accepted: one
  coherent, fluid, dark liquid-glass surface — the primary acceptance
  criterion of the refinement. The defaults shipped are the
  reference-measured set (S4.2_VISUAL_REFINEMENT_REPORT.md; previews
  in `tests/s4.2/previews/`).

## Step 3 — geometry & orientation regression (the surface follows the dock)

- **G1 — thickness sweep.** Panel thickness 48 / 64 / 96 (edit mode
  drag, or the S2 kit): the surface follows the window; the radius
  stays the rounded S2 clamp; nothing rectangular appears.
- **G2 — horizontal + vertical edges.** Move the panel to each of the
  four edges. Horizontal: the surface spans the dock; the lit rim
  stays on the top boundary. Vertical (left/right edge): the column
  renders inside the SAME glass capsule (the S4.1 W7 chain) — the rim
  stays on the top edge and the wash ramp still brightens toward the
  lower end (light from above, by design). Shadow rings may clip
  harder on the screen-edge side (they only have the window's floating
  ring to paint into) — documented graceful degradation, not a failure.
- **G3 — floating on/off.** Floating off: the capsule touches the
  screen edge; the shadow ring clips at the window edge on that side
  (expected). Floating on: the halo is visible in the 8 px gap.
- **G4 — content growth.** Launch/close applications: the capsule
  widens/shrinks with the content (the S4.1 ladder, unchanged); the
  surface never shows a lag, tear or rectangular artifact while
  resizing.

## Step 4 — interaction & performance spot checks

- **I1 — S3 interaction regression.** Left click (launch/activate),
  middle click (new instance), Shift+left, right click (the context
  menu with window actions), pin/unpin/reorder: ALL unchanged. The
  surface is pure decoration; any input problem is a stage FAIL.
- **P1 — idle CPU spot check.** With the dock idle for ~2 min:
  `pidstat -p $(pgrep -d, plasmashell) 5 5` — compare with the S3.6
  A-state record (tests/s3.6/results/). Expected: within noise of the
  S4.1 baseline (the surface adds only static scene-graph nodes; no
  animators, no timers). RSS growth from the surface: target < 1 MiB.
- **J1 — journal.** After the full matrix:
  `journalctl --user --since -30min | grep -iE "aerodock|qml.*error"` —
  expected: no AeroDock lines, no QML errors from the package.

## Tuning — the ONE place every visual value lives

All tuning parameters are properties at the top of
`panel/org.aerodock.panel/contents/ui/GlassSurface.qml` (defaults =
the refined reference-measured set):

| Property (default) | Meaning | Range |
| --- | --- | --- |
| `surfaceColor: "#272a30"` | the glass tint | fixed dark identity |
| `surfaceOpacity: 0.84` | fill translucency | 0.60–0.90 |
| `cornerRadius: 16` | capsule radius (S2 value) | 14–20 |
| `rimWidth: 1` / `rimOpacity: 0.30` / `rimInset: 16` | the single top-boundary lit line | 1 px / 0.10–0.40 / ≈ radius |
| `washAlpha: 0.010` | per-step brightness of the depth ramp | 0.005–0.03 |
| `washTop1..5: 13/20/27/34/42` | the ramp step boundaries (px from the top edge) | increasing |
| `shadowGrow1..4: 2/5/9/16` / `shadowAlpha1..4: 0.040/0.035/0.030/0.020` | the four soft halo rings (1 = innermost) | grows ≥ 1; alphas ≤ 0.10 |

Tuning round: edit the values → `kpackagetool6 --upgrade …` → restart
plasmashell (Step 1 commands) → re-judge. To preview WITHOUT touching
the live panel (a design aid — not a Plasma render):

```bash
python3 tests/s4.2/surface-preview.py      # needs python-pillow; writes previews/
```

The generator parses the constants FROM the shipped GlassSurface.qml,
so the previews always match the implementation. To remove the lit
rim entirely, set `rimOpacity: 0`; to flatten the depth ramp, set
`washAlpha: 0`.

## Rollback

The stage touched no config keys (the schema is unchanged), so the
rollback is purely the package:

```bash
# from the PREVIOUS stage's tree (the accepted S4.1 checkout):
kpackagetool6 --type Plasma/Applet --upgrade panel/org.aerodock.panel
systemctl --user restart plasma-plasmashell.service && sleep 5
```

The S4.1 package is byte-identical to this stage's except the
background block (see `git diff feature/aerodock-s4-1-responsive-geometry`
in this tree for the exact delta). No plasmashellrc keys are written by
AeroDock at any stage, so no config cleanup is needed.
