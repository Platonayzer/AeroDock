# AeroDock S2 — Dock Geometry Kit

Kit version: **S2-KIT-V3** (2026-12-02). Every mutating/verifying kit
file and the panel QML carry this banner; `s2-verify-config.sh` prints
it first. If your files do not mention `S2-KIT-V3`, you are running a
stale pre-fix kit — re-download the current fulltree.zip:

```bash
grep -rc "S2-KIT-V3" tests/s2/ panel/org.aerodock.panel/contents/ui/main.qml
# non-zero counts expected on 5 files
```

Stage S2 turns the working independent `org.aerodock.panel` Panel
containment into a compact, centered, floating dock. The kit configures
the **native PanelView window** through the Plasma scripting API
(bottom / center / fit-content / floating / always-visible); the QML
side reports its preferred content length and draws its own background.
The placeholder tiles are ADAPTIVE (S2-KIT-V3): their edge follows the
current panel thickness (`clamp(thickness - 2*margin, 8, 48)`), so they
can neither stick out of the capsule nor leave dead margins when the
panel is made thicker.

The stage contract and the reporting statuses (`PASS` / `FAIL` /
`BLOCKED` / `NOT TESTED` / `USER CONFIRMATION`) are defined in
`S2_REPORT.md` (§ 14.5). Runtime checks run on the target Manjaro
machine — the dev environment has no Plasma session.

## Prerequisites

- The S1 stage completed: the package is installed and an AeroDock
  panel instance exists (or you removed it and will create a new one
  with the S2 defaults).
- A running Plasma 6 Wayland session, `bash`, `journalctl`,
  `kreadconfig6`, one of `qdbus`/`qdbus6`/`dbus-send`.

Run every script as `bash tests/s2/<script>.sh`.

## Scripts

| # | Script | What it does | Changes anything? |
|---|--------|--------------|-------------------|
| 0 | `s2-configure-geometry.sh` | backs up the Plasma configs (via the S1 script), then applies bottom/center/fit/floating/none/height=64 to the **existing** AeroDock panel (identified by `type`, never a guessed id; refuses if several exist). If the panel was just created, run this script AGAIN once plasmashell finished creating its view — geometry applied before the view exists does not take effect (runtime lesson of 2026-11-29) | panel geometry only |
| 1 | `s2-create-dock.sh` | creates a **new** dock preconfigured with the same defaults (refuses when one already exists) | creates one panel |
| 2 | `s2-verify-config.sh` | dumps the geometry from the scripting API and the persisted `plasmashellrc` `[PlasmaViews][Panel N]` entries | no |
| — | `s2-eval.sh` | helper: run a JS file through `org.kde.PlasmaShell.evaluateScript` and show `[AERODOCK-S2]` journal lines | no |

## Expected results

Scripting API (runtime): `location=bottom alignment=center
lengthMode=fit floating=true hiding=none`.

`plasmashellrc` (persistence, enum-encoded): `panelLengthMode=1`,
`alignment=4`, `floating=1`, `panelVisibility=0` in
`[PlasmaViews][Panel <id>]` for the AeroDock containment id.

Visual: a compact centered rounded dock at the bottom with a small gap
from the screen edge; the width follows the placeholder count (edit
`placeholderCount` in `panel/org.aerodock.panel/contents/ui/main.qml`,
upgrade the package, restart plasmashell to see the width change).

## Geometry model (one screen)

```
screen edge
  ↑ 8 px native floating margin (PanelView, not QML)
  ┌─────────────────────────────────┐  ← PanelView window (compact!)
  │ internalMargin  ┌─────────────┐ │
  │ (QML padding)   │ ◔ ◔ ◔ ◔ ◔ │ │  ← placeholder row (S2.3, centered Row)
  │                 └─────────────┘ │
  └─────────────────────────────────┘
  window length = row.implicitWidth + 2·internalMargin   (Layout.preferredWidth)
  tile edge     = clamp(window thickness − 2·internalMargin, 8, 48)  (adaptive)
```

The window itself is sized by Plasma (`lengthMode=fit`): the shell
`views/Panel.qml` forwards `Layout.preferredWidth` to `panel.length`
and `PanelView::preferredSize()` shrinks the window to it. Nothing in
the QML reads the window geometry back — no circular sizing.
