# AeroDock S4.2 kit — Liquid Glass Surface: visual acceptance & tuning

**[AERODOCK-S4.2]** — stage kit for the S4.2 deliverable (the layered
Liquid Glass surface, research § 4.3 Option A). This kit runs ON THE
TARGET MACHINE (Manjaro / Plasma 6 / Wayland); the authoring
environment has no Plasma session, so **every row below starts NOT
TESTED** and is closed only by running it here.

**Component integration edition (2026-12-24).** The shipped visual
design is the SUPPLIED standalone `GlassSurface.qml` — the
authoritative implementation, integrated as-is (byte-identical; see
`GLASS_COMPONENT_INTEGRATION_REPORT.md`). The first edition rendered
as a framed panel — a 1 px outline, a second light line 2 px inside,
a floating 2 px highlight stripe near the top and shadow steps strong
enough to read as contours (the reported "triple outline"); the
second edition replaced them with a wash ramp. The integrated
component is ONE coherent glass material:

- `contents/ui/GlassSurface.qml` (the supplied component) — the three
  broad low-alpha border-only shadow bands (2/6/12 px at
  0.035/0.025/0.015 black, gated by one `shadowOpacity` master — one
  soft halo, not multiple frames), and the single translucent dark
  body (`#272a30` @ 0.84) carrying exactly ONE 1 px perimeter rim
  (white @ 0.19 — the single unified boundary). No wash ramp, no
  separate top line, no nested outline; every tuning value is still
  ONE named property (§ Tuning).
- `contents/ui/main.qml` — unchanged geometry: the same
  `GlassSurface { id: dockBackground; anchors.fill: parent }`
  instance, painted before the content; the radius clamp at half the
  shorter edge and the whole S4.1 geometry chain are untouched.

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

- **V1 — the integrated material.** At each display scaling
  (100 % / 150 % / 200 % — System Settings → Display → Scale):
  the capsule reads as a single piece of dark glass — ONE translucent
  body, ONE thin perimeter rim hugging the silhouette, a soft dark
  halo around the capsule, and NO other lines (no outline floating
  inside, no inner contour line, no horizontal stripe at the top —
  the previous triple-outline defect must be gone). Corners are
  cleanly rounded (no rectangular background sticking out, no seams,
  no clipping artifacts, crisp rendering at every radius).
- **V2 — wallpaper independence.** Set three very different wallpapers
  (very dark, mid-color, bright). The material stays the same (same
  tint, same rim, same halo); the wallpaper shows through subtly and
  its own brightness variations read as gentle depth. On a mid-tone
  wallpaper the dock must still be clearly separable (rim + halo).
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
  dark translucent glass body, one subtle perimeter rim, one soft
  shadow halo — the primary acceptance criterion of the integration
  (the dock uses the supplied component as-is). The defaults shipped
  are the supplied component's (previews in `tests/s4.2/previews/`).

## Step 3 — geometry & orientation regression (the surface follows the dock)

- **G1 — thickness sweep.** Panel thickness 48 / 64 / 96 (edit mode
  drag, or the S2 kit): the surface follows the window; the radius
  stays the rounded S2 clamp; nothing rectangular appears.
- **G2 — horizontal + vertical edges.** Move the panel to each of the
  four edges. Horizontal: the surface spans the dock; the perimeter
  rim follows the whole silhouette. Vertical (left/right edge): the
  column renders inside the SAME glass capsule (the S4.1 W7 chain) —
  the rim follows the rotated silhouette the same way. Shadow bands
  may clip harder on the screen-edge side (they only have the
  window's floating ring to paint into) — documented graceful
  degradation, not a failure.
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
the supplied component's set):

| Property (default) | Meaning | Range |
| --- | --- | --- |
| `glassTint: "#272a30"` | the glass tint | fixed dark identity |
| `glassOpacity: 0.84` | body translucency | 0.60–0.90 |
| `radius: 24` | requested corner radius (clamped to half the shorter edge) | 8–48 |
| `rimWidth: 1.0` / `rimOpacity: 0.19` | the single perimeter rim | 1 px / 0.10–0.40 |
| `shadowOpacity: 1.0` | master multiplier of the shadow halo | 0–1 |
| `shadowSpread1..3: 2/6/12` / `shadowAlpha1..3: 0.035/0.025/0.015` | the three soft halo bands (1 = innermost) | spreads ≥ 1, increasing; alphas ≤ 0.10 |
| `depthOpacity: 0.035` | optional subtle material depth (declared, low contrast) | ≤ 0.08 |

Tuning round: edit the values → `kpackagetool6 --upgrade …` → restart
plasmashell (Step 1 commands) → re-judge. To preview WITHOUT touching
the live panel (a design aid — not a Plasma render):

```bash
python3 tests/s4.2/surface-preview.py      # needs python-pillow; writes previews/
```

The generator parses the constants FROM the shipped GlassSurface.qml,
so the previews always match the implementation. To remove the rim
entirely, set `rimOpacity: 0`; to disable the shadow halo, set
`shadowOpacity: 0`.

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
