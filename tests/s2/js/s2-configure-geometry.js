/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later
*/

// AeroDock S2.1 — apply the dock geometry configuration to the
// EXISTING org.aerodock.panel instance (task §4).
// Kit version: S2-KIT-V3 (2026-12-02). If this banner is missing you
// are running an OLD kit — re-download the current fulltree.zip.
//
// The panel is identified by type (plugin id), never by a guessed id:
// panels() is enumerated and only a containment whose type() equals
// "org.aerodock.panel" is touched. Other panels are not modified.
//
// Configuration (verified against plasma-workspace 6.8.3
// shell/scripting/panel.cpp setters — values are compared
// case-insensitively and unknown strings are silently ignored):
//   location    "bottom"     Plasma::Types::BottomEdge + Horizontal formFactor
//   alignment   "center"     Qt::AlignCenter (window centered on the edge)
//   lengthMode  "fit"        LengthMode::FitContent (window hugs content)
//   floating    true         8 px native gap from the screen edge
//   hiding      "none"       NormalPanel (always visible in S2)
//   height      64           window thickness (PanelView::setThickness);
//                             target window for the 48px tile target
//                             size. RUNTIME FIX: the window thickness is
//                             owned by Plasma (plasmashellrc [PlasmaViews][Panel
//                             N][Defaults] "thickness"); QML
//                             Layout.preferredHeight does NOT control it,
//                             so without this call the tiles were
//                             vertically clipped by the default ~44px
//                             window (verified on the S2 acceptance
//                             screenshot, 2026-11-29). S2-KIT-V3 makes
//                             the tiles adaptive, so a different
//                             thickness no longer clips them — it just
//                             scales the tiles (48px cap at height 64).
//
// All setters apply IMMEDIATELY to a panel that already has its view
// (panel() != null branch in panel.cpp); the values are also persisted
// by PanelView to plasmashellrc automatically.

function findAeroDockPanels() {
    var found = [];
    var ps = panels();
    for (var i = 0; i < ps.length; ++i) {
        if (ps[i].type === "org.aerodock.panel") {
            found.push(ps[i]);
        }
    }
    return found;
}

var targets = findAeroDockPanels();

if (targets.length === 0) {
    print("[AERODOCK-S2] NO AeroDock panel found — nothing configured.");
    print("[AERODOCK-S2] Create one first: bash tests/s2/s2-create-dock.sh");
} else if (targets.length > 1) {
    // Refuse to guess between several instances; name them and stop.
    print("[AERODOCK-S2] REFUSED: " + targets.length
          + " AeroDock panels exist, pass an explicit id to configure:");
    for (var j = 0; j < targets.length; ++j) {
        print("[AERODOCK-S2]   id=" + targets[j].id);
    }
} else {
    var p = targets[0];
    print("[AERODOCK-S2] configuring AeroDock panel id=" + p.id
          + " (before: location=" + p.location
          + " alignment=" + p.alignment
          + " lengthMode=" + p.lengthMode
          + " floating=" + p.floating
          + " hiding=" + p.hiding
          + " height=" + p.height + ")");

    p.location = "bottom";
    p.alignment = "center";
    p.lengthMode = "fit";
    p.floating = true;
    p.hiding = "none";
    p.height = 64;

    print("[AERODOCK-S2] APPLIED id=" + p.id
          + " (after: location=" + p.location
          + " alignment=" + p.alignment
          + " lengthMode=" + p.lengthMode
          + " floating=" + p.floating
          + " hiding=" + p.hiding
          + " height=" + p.height + ")");
    print("[AERODOCK-S2] settings persist in plasmashellrc automatically.");
    print("[AERODOCK-S2] if the window still spans the screen, the panel was");
    print("[AERODOCK-S2] configured before its view existed — re-run this");
    print("[AERODOCK-S2] script once plasmashell finished creating the view,");
}
