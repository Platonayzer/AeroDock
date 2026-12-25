# AeroDock S4.2 kit — Liquid Glass Surface: visual acceptance & tuning

**[AERODOCK-S4.2]** — stage kit for the S4.2 deliverable (the layered
Liquid Glass surface, research § 4.3 Option A). This kit runs ON THE
TARGET MACHINE (Manjaro / Plasma 6 / Wayland); the authoring
environment has no Plasma session, so **every row below starts NOT
TESTED** and is closed only by running it here.

**Component integration edition 3 (2026-12-25, the compositor blur
edition).** The shipped visual design is the SUPPLIED standalone
`GlassSurface.qml` — the authoritative implementation, integrated
as-is (verbatim; see `GLASS_COMPONENT_INTEGRATION_REPORT.md` and
`S4.2_COMPOSITOR_BLUR_REPORT.md`). This edition changes the stage's
BLUR STORY, reversing the edition-2 fallback:

- **Real compositor blur, via KWin.** A Wayland panel cannot see the
  wallpaper under it, so the blur must be the compositor's job. The
  host gives up the old `NoBackground` contract:
  `Plasmoid.backgroundHints` is now `TranslucentBackground`, which
  makes PanelView call `KWindowEffects::enableBlurBehind(this,
  m_theme.blurBehindEnabled(), mask)` with the shell frame's mask
  (verified: plasma-workspace `shell/panelview.cpp` `updateMask()` —
  with `NoBackground` it unconditionally DISABLED blur; libplasma
  `Plasma::Theme::blurBehindEnabled()` defaults to true). The stock
  translucent panel background is therefore drawn UNDER the glass and
  KWin blurs everything behind it.
- **The component declares the compositor path:**
  `compositorBlur: true` on the `dockBackground` instance — the glass
  runs at the 0.52 translucency meant for compositor-blurred content
  showing through (0.90 without any blur path: the honest,
  nearly-opaque fallback). The component also offers an in-window
  `backdrop` blur path (ShaderEffectSource + MultiEffect) for hosts
  that own their background — NOT usable by a Wayland panel and
  deliberately never set by the dock.
- **The material is Canvas-painted** (editions 1-2 were
  Rectangle/Gradient stacks): three soft ring shadows grown around
  the capsule (shadowSpread 4/14/28 px at alpha 0.20/0.14/0.05,
  t² falloff, one `shadowOpacity` master), the dark glass tint, a
  soft top light, ONE broad diagonal sheen, ONE hairline rim
  (1 px, gradient brightest at the top-left and bottom-right) and a
  thin inner highlight. Every layer is drawn from the LIVE
  width/height through `paintKey` (a size/property signature that
  triggers the repaint) — the light features track every dock resize
  (the edition-2 user report "the glint is built from the empty
  dock and never changes with the dock size" is answered
  structurally; the preview generator self-checks it, see below).
- **What is now theme-dependent:** the system panel background under
  the glass follows the Plasma theme (its tint adds to the stack)
  and the stock panel opacity mode governs when the translucent
  variant (and with it the blur) is drawn — Opaque mode covers the
  blur with the solid svg. Both are accepted trade-offs of the
  QML-only blur path and are judged on row V7.

What the stage still deliberately does NOT do: no in-window
`backdrop` blur in the dock (a Wayland panel has no visible
background to grab), no texture layer, no settings/config keys, no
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
  renders as ONE dark GLASS capsule with the wallpaper BLURRED
  behind it (the compositor path; if the glass looks nearly opaque,
  see V7's gate checklist BEFORE filing a defect); icons unchanged;
  left / middle / right click all behave exactly as in S4.1 (the
  surface has no input handlers — if ANY interaction regressed, that
  is a FAIL, not a visual nit).

## Step 2 — the visual acceptance matrix (the plan's V-rows)

- **V1 — the integrated material.** At each display scaling
  (100 % / 150 % / 200 % — System Settings → Display → Scale):
  the capsule reads as ONE piece of dark frosted glass — the blurred
  backdrop shows through the 0.52 tint, a soft light falls from the
  top, ONE broad diagonal sheen crosses the left half, the hairline
  rim (brightest at the top-left and bottom-right corners) hugs the
  silhouette, and a thin inner highlight gives the edge its
  thickness. NO other lines (no outline floating inside, no
  full-width horizontal stripe, no stepped wash layers — the
  edition-1/edition-2 defects must stay gone). Corners are cleanly
  rounded (no rectangular background sticking out, no seams, no
  clipping artifacts, crisp rendering at every radius).
- **V2 — wallpaper independence.** Set three very different wallpapers
  (very dark, mid-color, bright). The GLASS LAYER stays the same
  (same tint, same rim, same halo); what changes is exactly the
  blurred backdrop showing through — on a busy wallpaper the dock
  must read as blurred (smear, no readable text), on a flat dark one
  the capsule must still be clearly separable (rim + halo).
- **V3 — theme dependence (CHANGED by this edition).** Switch Breeze
  Dark → Breeze Light → one third-party theme. The component's own
  constants stay fixed (no theme colors consumed by the glass), but
  the SYSTEM panel background under the glass now follows the theme
  (the price of the QML-only blur path) — judge: the dock stays a
  dark glass capsule in every theme, with a possibly different
  backdrop tint under it. If a theme's panel background is so opaque
  that the blur disappears, record it (known trade-off; mitigation is
  only the theme's own panel opacity, not our code).
- **V4 — native shadow coexistence.** Look at the gap between the
  capsule and the screen edge (the native 8 px floating gap): our own
  soft rings paint there; the theme's native window shadow
  (PanelShadows, attached regardless of backgroundHints) may also
  appear. Judge: `COMPLEMENTARY` (one soft shadow total) or `DOUBLE`
  (two visible dark bands). If DOUBLE: record it and decide the
  mitigation (accept / lower `shadowAlpha*` — see Tuning).
- **V5 — the empty capsule + first item.** Unpin everything and close
  all windows: a small text-free glass capsule (the S4.1 D3 geometry)
  with the SAME surface and the SAME blur behind it. Launch one
  application: the capsule grows to the one-item dock with no flash
  and no visual pop.
- **V6 — user visual sign-off on the tuned set.** After any tuning
  rounds (§ Tuning below), confirm the final look is accepted: one
  dark glass capsule, blurred backdrop showing through, the top
  light, the diagonal sheen, the hairline rim and the inner highlight
  — the primary acceptance criterion of the integration (the dock
  uses the supplied component as-is; previews in
  `tests/s4.2/previews/`, including the no-blur fallback comparison).
- **V7 — the compositor blur gates (NEW, this edition).** With a
  colorful/busy wallpaper set: (a) the area behind the dock is
  BLURRED (no readable content through the glass, only color);
  (b) the panel opacity mode (Plasma panel settings → the opacity
  toggle if the theme provides one): Adaptive/Translucent shows the
  blur, Opaque covers it with the solid svg — record which mode the
  dock is in and that Opaque is the documented degradation;
  (c) theme gate: a theme that ships `[BlurBehindEffect]
  enabled=false` in its metadata disables the blur entirely (known
  limitation — Breeze keeps it enabled). If (a) FAILS on Breeze with
  an Adaptive/Translucent panel, that is a real defect of this
  stage's hint change, not a tuning issue.
- **V8 — the light follows the dock size (NEW, this edition).** The
  edition-2 user report was "the light glint is built from the empty
  dock and never changes with the dock size". Launch and close
  applications so the capsule grows and shrinks: the sheen, the rim
  gradient and the inner highlight must track every resize
  IMMEDIATELY (the Canvas repaints through paintKey on every
  width/height change — no stale light from the old size, no flash,
  no lag). A stale or empty-dock-sized light feature is a FAIL of
  this row.

## Step 3 — geometry & orientation regression (the surface follows the dock)

- **G1 — thickness sweep.** Panel thickness 48 / 64 / 96 (edit mode
  drag, or the S2 kit): the surface follows the window; the radius
  stays the rounded S2 clamp; nothing rectangular appears.
- **G2 — horizontal + vertical edges.** Move the panel to each of the
  four edges. Horizontal: the surface spans the dock; the hairline
  rim follows the whole silhouette. Vertical (left/right edge): the
  column renders inside the SAME glass capsule (the S4.1 W7 chain) —
  the rim follows the rotated silhouette the same way. Shadow rings
  may clip harder on the screen-edge side (they only have the
  window's floating ring to paint into — the edition-3 spreads are
  4/14/28 px and the window ring is 8 px; documented graceful
  degradation, not a failure).
- **G3 — floating on/off.** Floating off: the capsule touches the
  screen edge; the shadow ring clips at the window edge on that side
  (expected). Floating on: the halo is visible in the 8 px gap.
- **G4 — content growth.** Launch/close applications: the capsule
  widens/shrinks with the content (the S4.1 ladder, unchanged); the
  surface never shows a lag, tear or rectangular artifact while
  resizing (this is V8's geometry half — both rows must pass).

## Step 4 — interaction & performance spot checks

- **I1 — S3 interaction regression.** Left click (launch/activate),
  middle click (new instance), Shift+left, right click (the context
  menu with window actions), pin/unpin/reorder: ALL unchanged. The
  surface is pure decoration; any input problem is a stage FAIL.
- **P1 — idle CPU spot check.** With the dock idle for ~2 min:
  `pidstat -p $(pgrep -d, plasmashell) 5 5` — compare with the S3.6
  A-state record (tests/s3.6/results/). Expected: within noise of the
  S4.1 baseline (the Canvas repaints ONLY on paintKey changes — a
  resize or a tuning-property change; no animators, no timers, no
  per-frame work while idle). Resizing the dock continuously should
  cost only the repaint, not grow scene-graph nodes. RSS growth from
  the surface: target < 1 MiB.
- **J1 — journal.** After the full matrix:
  `journalctl --user --since -30min | grep -iE "aerodock|qml.*error"` —
  expected: no AeroDock lines, no QML errors from the package.

## Tuning — the ONE place every visual value lives

All tuning parameters are properties at the top of
`panel/org.aerodock.panel/contents/ui/GlassSurface.qml` (defaults =
the supplied component's set):

| Property (default) | Meaning | Range |
| --- | --- | --- |
| `glassTint: "#101012"` | the glass tint identity (declared constant) | fixed dark identity |
| `glassOpacity` | 0.52 with a blur path active (`backdrop \|\| compositorBlur`), 0.90 without — the ternary IS the design | fixed by the blur mode |
| `radius: 24` | requested corner radius (clamped to half the shorter edge) | 8–48 |
| `rimOpacity: 0.50` / `rimWidth: 1.0` | the single hairline rim (gradient brightest top-left / bottom-right) | 0.10–0.60 / 1 px |
| `bodyDepth: 1.0` | master of the inner highlight's opacity | 0–1 |
| `upperReflection: 1.0` | the soft top light | 0–1.2 |
| `sideReflection: 1.0` | the broad diagonal sheen | 0–0.9 |
| `lowerReflection: 1.0` | the lowest top-light stop's mix | 0–1 |
| `frost: 0.0` | kept for compatibility, unused by this edition | — |
| `shadowOpacity: 1.0` | master multiplier of the ring shadow halo | 0–1 |
| `shadowSpread1..3: 4/14/28` / `shadowAlpha1..3: 0.20/0.14/0.05` | the three ring-shadow layers (1 = innermost, strongest) | spreads ≥ 1, increasing; alphas decreasing outward |
| `blurAmount: 1.0` | the IN-WINDOW backdrop blur strength (the `backdrop` path only — unused by the dock; the compositor's own blur is not tunable from QML) | 0–1 |
| `compositorBlur` | the HOST's declaration that KWin blur-behind is enabled — set to `true` by main.qml, not a tuning knob | — |
| `backdrop` | the host's in-window blur source item — never set by the dock (a Wayland panel cannot see the wallpaper) | — |

Tuning guidance: if the glass is too bright, lower `upperReflection`
then `rimOpacity` BEFORE `glassOpacity`; if it looks too flat, raise
`bodyDepth` or `sideReflection` slightly. The translucency itself is
governed by the blur MODE (0.52/0.90), not by a free alpha — do not
hand-tune the ternary.

Tuning round: edit the values → `kpackagetool6 --upgrade …` → restart
plasmashell (Step 1 commands) → re-judge. To preview WITHOUT touching
the live panel (a design aid — not a Plasma render; it SIMULATES the
compositor blur by blurring the wallpaper region behind the capsule
and also renders the no-blur fallback for comparison):

```bash
python3 tests/s4.2/surface-preview.py      # needs python-pillow; writes previews/
```

The generator parses the tuning properties, the shadow-ring layer
table and every Canvas gradient (geometry and stop coefficients) FROM
the shipped GlassSurface.qml, so the previews always match the
implementation; it also runs a scaling SELF-CHECK (the lower-edge
light extent must grow with the dock width — a size-frozen light
feature fails the run) and refuses to write previews if the parsed
stack does not match the supplied edition.

## Rollback

The stage touched no config keys (the schema is unchanged; the
backgroundHints change lives in the package QML, not in any user
config), so the rollback is purely the package:

```bash
# from the PREVIOUS stage's tree (the accepted edition-2 checkout):
kpackagetool6 --type Plasma/Applet --upgrade panel/org.aerodock.panel
systemctl --user restart plasma-plasmashell.service && sleep 5
```

The edition-2 package differs from this stage's in the component, the
`GlassSurface` instance (`compositorBlur: true`) and the
`backgroundHints` line (see `git diff` in this tree for the exact
delta). No plasmashellrc keys are written by AeroDock at any stage, so
no config cleanup is needed.
