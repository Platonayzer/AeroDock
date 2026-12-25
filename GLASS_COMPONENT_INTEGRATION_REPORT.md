# AeroDock — GLASS COMPONENT INTEGRATION REPORT

**[AERODOCK-S4.2 / COMPONENT INTEGRATION EDITION 2 — the glossy /
viscous material]** — 2026-12-24
**Stage scope:** integrate the supplied standalone `GlassSurface.qml`
(the authoritative visual implementation) into the existing AeroDock
panel package. This is a component integration task ONLY: no S4.3
work, no feature development, no redesign of the component.

---

## 1. Summary — why edition 2

Component edition 1 (the flat standalone component integrated
earlier the same day) rendered as **a flat grey plate**: one uniform
`#272a30` fill at 0.84 opacity with a single border and no material
depth — the user's reported defect ("подложка получилась плоской
плашкой с полупрозрачной серой заливкой"). The user supplied the
corrected component — **the glossy / viscous material edition** —
and asked for fluidity (текучесть), volume (объём) and gloss (блеск).

The supplied edition-2 component (185 lines, pure QtQuick `Item`, no
Plasma-specific imports, no C++, no shaders, no effects, no timers,
no images, no input handlers) replaced edition 1 **verbatim —
byte-identical to the supplied specification, not redesigned, not
reinterpreted, not re-implemented.** The host integration in
`main.qml` required **zero code changes**: the existing instance
keeps its `dockBackground` id, its `anchors.fill: parent` geometry,
its declaration position behind all dock content, and no input
handlers. All compatibility adjustments were made OUTSIDE the
component (validator pins, the S4.2 preview generator, the kit
README, and comment-only documentation updates in `main.qml`); the
component's public properties and their defaults are untouched.

Final acceptance state (static scope): the dock draws **one dark
glossy glass capsule with layered material depth** — a multi-stop
gradient body, three curved gradient reflections, ONE continuous
perimeter rim and ONE soft shadow halo — with no full-width top
stripe and no nested outline anywhere in the component.

Verdict (see § 8 for the honest verification split):
**INTEGRATION PASSED** (static + automated validation green; real
KDE Plasma runtime and visual verification remain NOT TESTED in this
authoring environment — the kit rows are the USER CONFIRMATION gate).

---

## 2. The supplied component — what was verified

Edition 2 was verified structurally BEFORE integration (60 automated
structural probes, all green):

- **Form:** root is a plain `Item` with `id: root`; exactly one
  import (`QtQuick`); braces balanced; SPDX header present; no
  Plasma/Kirigami/TaskManager/host identifiers — a self-contained
  visual leaf.
- **The stack — exactly 9 Rectangles in paint order:** the three
  border-only shadow bands (12/6/2 px spreads at 0.022/0.045/0.075
  black, each gated by the `shadowOpacity` master, grown around the
  capsule), the multi-stop gradient glass body (six vertical
  `GradientStop`s whose alphas scale with `glassOpacity`, gated by
  `bodyDepth`), the three curved reflections (the rotated
  upper-left specular at 17°, the wide central reflection at −7°,
  the lower bounce — gated by `upperReflection`, `sideReflection`,
  `lowerReflection`), the single continuous rim
  (`Qt.rgba(0.82, 0.88, 0.98, rimOpacity)`, `rimWidth`), and the
  partial-width lower-edge glint (a horizontal gradient, opacity
  0.42, at `y: height − rimWidth − 1` — never a top stripe).
- **Gradient inventory:** 5 gradients (body + 3 reflections vertical,
  glint horizontal), 20 gradient stops — all as specified.
- **Geometry contract:** `implicitWidth/implicitHeight` defaults
  only (no hard `width/height/x/y` on the root); the host provides
  geometry; `effectiveRadius` keeps the accepted S2 clamp
  (`Math.min(radius, Math.min(width, height) / 2)`); the component
  never resizes or repositions the panel.
- **No input handling, no clipping:** no `MouseArea`/`TapHandler`/
  `HoverHandler`/`WheelHandler`; the component cannot intercept
  pointer events; no `clip` anywhere (the shadow halo is not cut).
- **The full S4 ban list holds:** no `ShaderEffect`, `MultiEffect`,
  blur effects, `Timer`, `Canvas`, `Image`, `Behavior`, `layer`,
  network tokens — QtQuick `Rectangle` + `Gradient` primitives only.
- **All 16 public tuning properties** ship with the supplied
  defaults (`glassTint #171b22`, `glassOpacity 0.94`, `radius 25`,
  `rimOpacity 0.34`, `rimWidth 1.0`, `bodyDepth 1.0`,
  `upperReflection 1.0`, `lowerReflection 0.55`,
  `sideReflection 0.75`, `shadowOpacity 1.0`, `shadowAlpha1..3`
  0.075/0.045/0.022, `shadowSpread1..3` 2/6/12).

Two source observations (recorded, NOT modified — the component is
authoritative):

1. `glassTint` is declared but not referenced by the gradient stops
   (the body colors come entirely from the stops). It stays as the
   declared identity constant.
2. The reflections deliberately extend beyond the capsule bounds
   (the upper specular starts 30 % of the height above the body).
   Only the panel window's own bounds can crop that spill — nothing
   in the shell's Panel.qml clips it (verified earlier); with the
   default 8 px floating margin the spill softens at the window
   edge. Same pre-existing fact for the 12 px outermost halo band.
   No action taken (a change would alter the supplied design).

**Real compositor background blur is NOT implemented — there is no
real background blur** — the component itself says so ("a material
treatment, not true compositor blur/refraction"); the existing
AeroDock `NoBackground` PanelView contract disables blur-behind
(verified, plasma-workspace 6.8.4 `panelview.cpp:1378-1382`, same in
6.7.5). The depth is the gradient approximation, not blur-based
translucency. No blur claim is made anywhere in this integration.

---

## 3. Files changed

| File | Change | Component touched? |
| --- | --- | --- |
| `panel/.../contents/ui/GlassSurface.qml` | replaced with the supplied edition-2 component, verbatim | YES — it IS the component |
| `panel/.../contents/ui/main.qml` | comment-only updates (3 comment blocks describe the new material); **QML code byte-identical** (verified by comment-stripped diff) | no |
| `tests/validate.py` | S4.2 pins re-aimed at the edition-2 stack (dated amendments; see § 4) | no |
| `tests/s4.2/surface-preview.py` | rewritten: renders the parsed full layer stack (see § 4) | no |
| `tests/s4.2/README.md` | edition block, V1/V6 acceptance wording, tuning table updated | no |

No other file was touched. `TasksModel`, `TaskIcon`,
`TaskContextMenu`, `TaskTools.js`, configuration (`main.xml`) and
package `metadata.json` are unchanged. The S4.1 geometry chain is
unchanged. Nothing was committed, pushed or merged; the GitHub
repository was not touched (inspection only, as instructed).

The host instance remains exactly:

```qml
GlassSurface {
    id: dockBackground

    anchors.fill: parent
}
```

— declared before `dockRow`/`dockColumn` (painted behind all dock
content), setting no tuning property (the component defaults ARE
the stage set), owning no geometry, no input handlers, no shadow or
rim duplicated in `main.qml`.

---

## 4. Compatibility adjustments (all OUTSIDE the component)

The smallest possible changes, none of them visual:

1. **`tests/validate.py` (S4.2 pins, dated amendments — the
   convention):** the stack pin follows the authoritative component
   (9 Rectangles: 3 shadow bands + gradient body + 3 reflections +
   rim + glint; 4 transparent fills; 5 gradients / 20 stops; the
   rim color spec; the glint's lower-edge partial-width spec; the
   paint-order pin). A dated amendment sanctions `Rectangle` +
   `Gradient` as the primitive set (still no shaders/effects/
   layers/timers/images). The tuning-property pin follows the new
   public API (edition-2 property set; `glassOpacity` sanity window
   widened to 0.60–0.98 for the darker 0.94 body; the README's
   sensible reflection ranges). The prior-edition API ban list grew
   `depthOpacity` (edition 1's property, fully removed).
2. **`tests/s4.2/surface-preview.py` (the design-aid renderer):**
   rewritten as a generic parser of the component itself — it now
   parses every Rectangle layer (geometry bindings, anchors,
   border, gradient stops, rotation, opacity) from the shipped QML
   and composites them in paint order (linear stop interpolation,
   rounded masks, rotation around the item center, QML-style
   border-over-fill). The previews can no longer drift from the
   implementation at all — properties, stops and geometry all come
   from the component file (the ladder-equality discipline taken to
   its conclusion).
3. **`tests/s4.2/README.md`:** the kit's edition block, V1/V6
   acceptance wording and the tuning table describe the glossy
   material; the user's tuning guidance (lower `upperReflection` /
   `rimOpacity` before `glassOpacity`; sensible reflection ranges)
   is folded into § Tuning.
4. **`main.qml`:** three comment blocks updated to describe the
   edition-2 material (comment-only; the comment-stripped file is
   byte-identical to edition 1's — verified).

---

## 5. The rendered design (static preview evidence)

The preview generator produced the 6 scenario previews from the
shipped component (`tests/s4.2/previews/`; a Pillow approximation
of the scene-graph compositing, NOT a Plasma render). A numeric
contract check against the LIGHT-wallpaper horizontal preview
(10/10 passed) — with the body profile predicted analytically from
the component's own parsed gradient stops:

| Measured property | Value | Meaning |
| --- | ---: | --- |
| rim at top / bottom boundary | +77 / +82 L vs body | the single continuous contour is clearly present |
| volume: top band vs core | +50 L | the multi-stop gradient reads as depth, NOT a flat plate |
| volume: bottom vs core | +22 L | the brighter lower glass edge |
| max adjacent-row jump (interior) | 21 L | smooth profile — no hard internal stripe |
| upper reflection vs body-only prediction | +16 L | the curved specular is present on top of the body |
| lower-edge glint vs body-only prediction | +34 L | the partial-width glint is present |
| halo: preview vs wallpaper at +4 px | −13 L mean | the three shadow bands merge into one soft halo |
| body core luminance over a light wall | L 39 | the glass reads dark |
| icon tile color at icon center | dev ≤ 12/255 | the content still paints ABOVE the surface |

---

## 6. Static and Automated validation

All green in this authoring environment:

- `python3 tests/validate.py` — **all 1315 checks passed** (the S4.2
  section includes the edition-2 pins of § 4).
- `node --test tests/s4.1/ladder-equality.mjs` — 1 pass, 0 fail,
  1 explained skip (the inverse-gate test, skipped precisely because
  the S4.1 ladder IS present — the healthy state).
- `bash tests/s3.6/run-behavior-tests.sh` — **28/28 pass** (the
  S3.3 dispatcher behavior against the real `TaskTools.js`).
- `python3 tests/s4.2/surface-preview.py` — 6 previews, all
  non-blank (non-white 1.000), constants parsed from the shipped
  component (printout in § 2).
- Component structural verification — 60/60 probes (§ 2).
- `main.qml` comment-only proof — comment-stripped diff identical.
- **qmllint is NOT available** in this environment (no Qt
  toolchain) — QML syntax was checked statically: balanced braces,
  single `QtQuick` import, plain-Item root, whitelisted construct
  scan, and the preview generator's full-parse of the file (a
  parse failure would abort it). This is a static syntax check,
  not a compiler pass.

**What is NOT run here:** anything needing a real Plasma session —
installation (`kpackagetool6`), plasmashell restart, the V1–V6
visual matrix, interaction regression on a live desktop, idle-CPU
spot checks. **Runtime verification is NOT TESTED** and stays the
target machine's gate (below).

---

## 7. Target-machine verification (the kit, NOT TESTED here)

Run `tests/s4.2/README.md` on the Manjaro / Plasma 6 / Wayland
machine (rows V0–V6, G1–G4, I1, P1, J1). For edition 2, the
decisive rows:

- **V0/V1:** the capsule reads as one piece of dark glossy glass
  with curved reflections — not a flat grey plate, and no
  triple outline / no full-width top stripe.
- **I1:** left/middle/right click, pin/unpin/reorder unchanged
  (the surface adds no input handlers — any input regression is a
  stage FAIL).
- **P1:** idle CPU within noise of the S4.1 baseline (9 static
  rectangles, 5 gradients; no animators, no timers, no offscreen
  layers — but the actual rendering cost must be measured on the
  target, e.g. fractional-GPU cost of 5 gradient textures at
  200 % scaling).
- **USER CONFIRMATION (V6):** the visual sign-off on the glossy
  material, including the reflection intensity tuning guidance.

---

## 8. Rollback

The stage touched no config keys (the schema is unchanged), so the
rollback is purely the package:

- **To component edition 1 (the flat plate):** restore
  `GlassSurface.qml` from `AeroDock_GLASS_INTEGRATION_COMPLETE.zip`
  (the previous complete archive, in `download/`) and re-run
  `kpackagetool6 --type Plasma/Applet --upgrade
  panel/org.aerodock.panel` + restart plasmashell.
- **To the accepted S4.1 package:** per `tests/s4.2/README.md`
  § Rollback (the S4.1 checkout upgrade path).
- A file copy of edition 1 is also kept outside the repository at
  `work/GlassSurface_flat_component_edition_backup.qml`.

---

## 9. Verdict

**INTEGRATION PASSED** — static and automated scope only: the
supplied glossy / viscous component is installed verbatim, the host
contract is untouched (geometry, stacking, no input), every static
and behavioral regression suite is green, and the preview evidence
matches the component's own parsed specification. The real KDE
Plasma runtime and the visual acceptance matrix remain NOT TESTED
in this environment and require the target machine + USER
CONFIRMATION. Stopping here as instructed — no S4.3 work was
started.
