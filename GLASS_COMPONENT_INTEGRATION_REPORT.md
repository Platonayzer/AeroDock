# AeroDock — GLASS COMPONENT INTEGRATION REPORT

**[AERODOCK-S4.2 / COMPONENT INTEGRATION EDITION]** — 2026-12-24
**Stage scope:** integrate the supplied standalone `GlassSurface.qml`
(the authoritative visual implementation) into the existing AeroDock
panel package. This is a component integration task ONLY: no S4.3
work, no feature development, no redesign of the component.

---

## 1. Summary

The supplied standalone `GlassSurface.qml` (98 lines, pure QtQuick
`Item`, no Plasma-specific imports, no C++, no effects) replaced the
previous S4.2 in-house surface implementation **verbatim —
byte-identical to the attached file, not redesigned, not reinterpreted,
not replaced with a new implementation of my own.** The host
integration in `main.qml` was already compatible and required **zero
code changes**: the existing instance keeps its `dockBackground` id,
its `anchors.fill: parent` geometry, its declaration position behind
all dock content, and it passes no input handlers through. All
compatibility adjustments were made OUTSIDE the component (validator
pins, the S4.2 preview generator, the kit README, and comment-only
documentation updates in `main.qml`); the component's public properties
and their defaults are untouched.

Final acceptance state: **the dock now draws exactly one dark
translucent glass body, one subtle perimeter rim, and one soft shadow
halo** — the previous triple-outline appearance and the separate top
stripe are structurally impossible in the shipped component (it
contains exactly one light border — the body's own rim — and no
separate top-line rectangle of any kind).

Verdict (see § 7 for the honest verification split):
**INTEGRATION PASSED** (static + automated validation green; real
KDE Plasma runtime and visual verification remain NOT TESTED in this
authoring environment — the kit rows below are the USER CONFIRMATION
gate).

---

## 2. What was integrated

The supplied component (source of truth for the visual design):

- `panel/org.aerodock.panel/contents/ui/GlassSurface.qml` — installed
  byte-for-byte from the attached file (`cmp` verified 0 differences;
  98 lines, SPDX-License-Identifier: GPL-3.0-or-later, `import QtQuick`
  only).

Its visual contract, exactly as authored (not modified by me):

| Element | Implementation | Tuning |
| --- | --- | --- |
| Glass body | ONE `Rectangle`, `anchors.fill: parent`, `Qt.rgba(glassTint, glassOpacity)` | `glassTint: "#272a30"`, `glassOpacity: 0.84` |
| Perimeter rim | The body's OWN `border` (the single unified boundary) | `rimWidth: 1.0`, `rimOpacity: 0.19` |
| Shadow halo | THREE broad border-only rounded rectangles grown around the capsule (2/6/12 px), each gated by one master | `shadowSpread1..3`, `shadowAlpha1..3` (0.035/0.025/0.015), `shadowOpacity: 1.0` |
| Corner radius | `effectiveRadius` = `Math.max(0, Math.min(radius, Math.min(width, height) / 2))` | `radius: 24` |
| Optional depth | Declared public property only (no layer consumes it) | `depthOpacity: 0.035` |
| Fallback size | `implicitWidth/implicitHeight` (320×76) — inert at the anchored use site | — |

What the component intentionally does NOT contain (both prior
in-house editions' defect sources, now structurally gone): no nested
outline, no inset glow border, no floating top highlight pill, no
five-wash ramp, no separate rim rectangle, no gradients, no shaders,
no layers, no effects, no timers, no images, no network, no input
handlers (no input interception — the surface has no MouseArea /
TapHandler / HoverHandler of any kind).

The component does not implement real wallpaper background blur, and
this report does not claim that it does (§ 6).

## 3. Host contract preserved (the integration side)

Inspected before editing: repository Git state (branch
`feature/aerodock-s4-2-liquid-glass-surface`, uncommitted S4.2 work
preserved — see § 9), `main.qml`, the previous `GlassSurface.qml`,
every reference to `dockBackground` / `GlassSurface` in the tree
(`main.qml` instance, `tests/validate.py` pins,
`tests/s4.2/surface-preview.py`, kit README, the two S4.2 reports —
no other QML/JS file references the component API).

The host-side integration required NO changes:

- **Instance unchanged, byte-identical** to the S4.2 editions:
  `GlassSurface { id: dockBackground; anchors.fill: parent }` — the
  `dockBackground` id is kept (referenced by the validator pins and
  the stage docs), no own width/height/x/y, no `z`, no property
  overrides (the component's defaults ARE the shipped set), no
  `clip` introduced anywhere (the shadow halo extends up to 12 px
  beyond the item bounds into the window's native floating ring —
  the same rendering situation as the previous edition's 16 px rings;
  verified: no `clip:` token exists in any panel QML file).
- **Behind all content:** the instance is declared BEFORE
  `dockRow`/`dockColumn`/`dockRepeater`; sibling paint order (no z
  overrides anywhere) keeps the surface behind the icons. Pinned by
  validator check S4.2-06.
- **No pointer interception:** the component contains no input
  handlers; the delegate's TapHandlers (left/middle/right) and all
  S3.x interactions are untouched.
- **Geometry untouched:** the responsive S4.1 ladder, `ladderFit`,
  tileEdge/hostFit/effFit chain, Layout reports, TasksModel,
  TaskIcon, TaskContextMenu, TaskTools.js, configuration schema and
  package metadata are all unmodified (the `ladder-equality` suite
  still proves the shipped `ladderFit` equals the 500-case oracle).
  The component never resizes or repositions the panel: it declares
  no Layout attached properties and no hard width/height/x/y (its
  implicit sizes are fallback defaults only, inert under
  `anchors.fill`).
- **No duplicated surface:** no second background, border, rim or
  shadow was added in `main.qml`; `Plasmoid.backgroundHints:
  NoBackground` is unchanged.

## 4. Files changed

| File | Change |
| --- | --- |
| `panel/org.aerodock.panel/contents/ui/GlassSurface.qml` | **REPLACED** with the supplied component, byte-identical (98 lines). The previous in-house refined edition (256 lines) is superseded; its content is preserved in this tree's git history context and in the two S4.2 reports. |
| `panel/org.aerodock.panel/contents/ui/main.qml` | **Comments only.** Three comment blocks (the header surface paragraph, the constants-block note, the background-block note) updated to describe the integrated component instead of the superseded wash-ramp edition. The `GlassSurface { id: dockBackground; anchors.fill: parent }` instance and every code line are unchanged. |
| `tests/validate.py` | S4.2 pin set updated to the integrated component's contract (edition-independent host pins unchanged): stack = 4 Rectangles / 3 transparent border-only bands / ONE light border (the body rim) / no wash or rim rects / prior-edition API fully gone; tuning pins = the component's 13 public properties with sanity ranges; leaf pins ban host identifiers; S4.2-01 additionally requires this report; new S4.2-14 pins this report's contract. Net effect: the validator still verifies every intent (one boundary, no extra lines, pure-QtQuick leaf, no effects) against the NEW authoritative file. |
| `tests/s4.2/surface-preview.py` | Parses and re-renders the integrated component's stack (3 shadow bands + one rimmed body) from the shipped file's constants; previews regenerated (6/6, all non-blank). |
| `tests/s4.2/README.md` | Kit description and tuning table updated to the integrated component (all V-rows, steps, markers and the rollback procedure kept). |
| `GLASS_COMPONENT_INTEGRATION_REPORT.md` | NEW — this report. |

Untouched (as required): TasksModel wiring, TaskIcon.qml,
TaskContextMenu.qml, TaskTools.js, configuration
(`contents/config/main.xml` — still exactly one key), package
metadata (`metadata.json`), all geometry code, the two historical
S4.2 reports, everything under `package/` (P1 legacy), all S1–S4.1
kits and reports.

## 5. Static validation results (this environment)

| Check | Result |
| --- | --- |
| `python3 tests/validate.py` | **OK: all 1295 checks pass** (baseline before this task: 1278; the S4.2 pin set was re-targeted at the integrated component and extended with this report's S4.2-14 contract pins — every prior intent preserved: one boundary, no extra lines, pure-QtQuick leaf, no effects, geometry untouched). |
| `node --test tests/s4.1/ladder-equality.mjs` | **PASS** — the shipped `ladderFit` extracted from `main.qml` still equals the Python oracle over all emitted cases (the gate-status test is skipped because the ladder IS present — the expected healthy state). Geometry unchanged. |
| `node --test tests/s3.6/tasktools-tests.mjs` | **PASS 28/28** — behavior regression green. |
| `python3 tests/s4.2/surface-preview.py` | **6/6 previews rendered from the PARSED shipped component constants; all non-blank.** (Design aid, not a Plasma render.) |
| Numeric preview profile check | **6/6 PASS** — a luminance profile through the regenerated light-wallpaper preview verifies the rendered contract: ONE light rim at each straight boundary (top L 99 / bottom L 83 vs body L 54), a uniform flat translucent body with NO internal bright stripe (max interior deviation 3 L in the clean bands), the body clearly darker than the wallpaper, and the soft halo present on both sides. (Check of the design-aid render, not a Plasma render; the checker lives outside the package at the authoring stage.) |
| QML syntax tooling (`qmllint`) | **Not available in this environment** (unchanged since S4.2). Syntax was validated structurally: brace/quote balance on every panel QML file (validator pins), the component's single-import/plain-Item form, and the preview generator's successful parse of every declared property. The first real syntax/render gate remains kit row V0 on the target machine. |
| Component byte-identity | `cmp` between the attached file and the installed file: **identical**. |
| Shadow clipping risk | No `clip:` token in any panel QML file (grep) — the halo renders into the native floating ring. |

## 6. What is deliberately NOT claimed

- **No real background blur.** The component provides a translucent
  material treatment only; there is no real background blur behind
  the dock window. This is the verified, documented situation since
  S4.2: with `Plasmoid.backgroundHints: NoBackground`,
  `PanelView::updateMask()` explicitly disables blur-behind and
  background contrast for this panel window (plasma-workspace 6.8.4
  `panelview.cpp:1378-1382`, re-verified against 6.7.5). The
  translucency IS the documented fallback.
- **No visual verification claim.** This authoring environment has
  no KDE Plasma session: nothing here was rendered by plasmashell.
  The previews are Pillow approximations of the flat layer stack
  (same constants, same geometry math) — an authoring aid, not a
  Plasma render.
- No performance numbers are claimed (the component adds only
  static scene-graph nodes; the idle-CPU spot check P1 runs on the
  target machine).

## 7. Honest verification split

| Layer | Status |
| --- | --- |
| Static / structural (validator, grep, byte-identity) | **DONE — PASS** |
| Automated behavior regression (S3.6, S4.1 equality) | **DONE — PASS** |
| Real KDE Plasma runtime (install, restart, journal) | **NOT TESTED** (authoring environment) |
| Visual acceptance in a real Plasma session | **NOT TESTED** — USER CONFIRMATION required (kit rows below) |

## 8. Manual verification checklist (run on the target machine)

Run the full kit: `tests/s4.2/README.md` (component integration
edition). Minimum rows:

1. **V0** — `kpackagetool6 --type Plasma/Applet --upgrade
   panel/org.aerodock.panel`, restart plasmashell, journal clean.
   The dock must render as ONE dark translucent glass capsule:
   exactly one perimeter rim and one soft shadow halo; NO
   triple-outline stack, NO separate horizontal line along the top
   edge. Icons unchanged; left/middle/right click behave exactly as
   in S4.1 (the surface has no input handlers — any interaction
   regression is a FAIL, not a visual nit).
2. **V1–V6** — the visual acceptance matrix (scaling, wallpaper and
   theme independence, native-shadow coexistence, empty capsule,
   final sign-off: one dark translucent glass body, one subtle
   perimeter rim, one soft shadow halo).
3. **G1–G4** — geometry/orientation regression (thickness sweep,
   four edges, floating on/off, content growth): the surface follows
   the dock; the radius stays clamped at half the shorter edge.
4. **I1 / P1 / J1** — interaction regression, idle CPU spot check,
   journal scan.
5. Confirm the shadow halo is not clipped at the window edge on
   floating edges (graceful degradation, documented in G2/G3).

## 9. Git state and safety

- Branch: `feature/aerodock-s4-2-liquid-glass-surface` (HEAD
  `a1be74d`, the S4.1 commit; second parent `c9176aa`, the S3-final
  baseline). No branch, commit, push, merge or GitHub operation was
  performed — the GitHub repository was used for inspection only,
  and all work happened in the local working copy.
- The user's pre-existing uncommitted S4.2 work (`.gitignore`,
  `main.qml`, `tests/validate.py` modifications; the untracked
  S4.2 reports, `GlassSurface.qml` and `tests/s4.2/`) was preserved
  and extended, never reset or discarded. Final `git status` after
  the integration: modified `.gitignore`, `main.qml`,
  `tests/validate.py`; untracked `GLASS_COMPONENT_INTEGRATION_REPORT.md`
  (new), `S4.2_REPORT.md`, `S4.2_VISUAL_REFINEMENT_REPORT.md`,
  `panel/org.aerodock.panel/contents/ui/GlassSurface.qml`,
  `tests/s4.2/` — exactly the pre-task set plus this report.
- Rollback: the stage still touches no config keys (schema
  unchanged), so the rollback is purely the package — re-install
  the previous accepted tree (the S4.2 refined edition's
  `GlassSurface.qml` and the matching validator/kit files) with
  `kpackagetool6 --type Plasma/Applet --upgrade
  panel/org.aerodock.panel` and restart plasmashell. Within this
  tree, `git checkout -- panel/.../ui/GlassSurface.qml` (plus the
  matching test files) restores the pre-integration surface.

## 10. Known limitations

- The shadow halo is composited from three discrete border-only
  bands (the component's authoritative design). On non-floating
  edges the bands clip at the window edge — the documented graceful
  degradation of every S4.2 edition.
- `radius: 24` is the component's authored default (the previous
  in-house edition used 16). It is still clamped to half the
  shorter edge, so thin panels render a full capsule exactly as
  before; the visual difference (rounder corners on thick panels)
  is part of the supplied design and is subject to the V-row
  sign-off, tunable via the public `radius` property without
  editing the component.
- `depthOpacity` is declared in the public API but consumed by no
  layer in the authored file; it is preserved verbatim (an
  integration task must not "complete" the component's design).
- `implicitWidth/implicitHeight` (320×76) are fallback defaults;
  they are inert at the anchored use site and never resize the
  panel (no Layout properties, no hard width/height).

## 11. Stop condition

Integration and testing are complete; this stage stops here. No
S4.3 or other development stage was started. Waiting for user
approval (the V-rows above are the acceptance gate).
