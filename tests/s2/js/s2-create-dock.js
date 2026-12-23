/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later
*/

// AeroDock S2.1 — create a NEW AeroDock dock preconfigured with the
// S2 geometry defaults (task §4, "defaults for future installations").
// Kit version: S2-KIT-V3 (2026-12-02). If this banner is missing you
// are running an OLD kit — re-download the current fulltree.zip.
//
// Guarded: refuses to run when an org.aerodock.panel instance already
// exists (use js/s2-configure-geometry.js for that one instead), so a
// double invocation can never create duplicate docks.
//
// The property strings are the verified scripting-API values
// (plasma-workspace 6.8.3 shell/scripting/panel.cpp):
//   "bottom" / "center" / "fit" / floating:true / "none"
// When the view does not exist yet the setters write the KConfig group
// of the new panel (panelLengthMode, alignment, floating,
// panelVisibility), and PanelView::restore() applies them as the view
// is created — this is the "defaults for new installations" path that
// needs no manual post-install configuration.

var existing = panels();
var already = 0;
for (var i = 0; i < existing.length; ++i) {
    if (existing[i].type === "org.aerodock.panel") {
        ++already;
    }
}

if (already > 0) {
    print("[AERODOCK-S2] REFUSED: an AeroDock panel already exists ("
          + already + "). Configure it instead: "
          + "bash tests/s2/s2-configure-geometry.sh");
} else {
    var p = new Panel("org.aerodock.panel");

    p.location = "bottom";     // bottom edge, horizontal form factor
    p.alignment = "center";    // centered on the edge
    p.lengthMode = "fit";      // window length follows content
    p.floating = true;         // native floating gap from the edge
    p.hiding = "none";         // always visible (S2)
    p.height = 64;             // window thickness: target 48px tiles + 2 * margin 8
                               // (S2-KIT-V3: tiles are adaptive, so any
                               // thickness just rescales them, 48px cap)

    // RUNTIME FIX (2026-11-29): at `new Panel(...)` time the panel has
    // no view yet, so the scripting setters above write to the config
    // groups that PanelView::restore() reads with DIFFERENT defaults —
    // in particular panelLengthMode defaults to FillAvailable there
    // (panelview.cpp:861). Re-assert the geometry after plasmashell
    // creates the view: run s2-configure-geometry.sh (the script prints
    // this reminder below as well).

    print("[AERODOCK-S2] CREATED AeroDock dock id=" + p.id
          + " type=" + p.type
          + " location=" + p.location
          + " alignment=" + p.alignment
          + " lengthMode=" + p.lengthMode
          + " floating=" + p.floating
          + " hiding=" + p.hiding);
    print("[AERODOCK-S2] TO REMOVE THIS DOCK LATER RUN:");
    print("[AERODOCK-S2]   tests/s1/s1-remove-test-panel.sh " + p.id);
    print("[AERODOCK-S2] NOTE: geometry was set while the panel had no view");
    print("[AERODOCK-S2] yet (new Panel). After plasmashell creates it, run");
    print("[AERODOCK-S2] bash tests/s2/s2-configure-geometry.sh to re-assert");
}
