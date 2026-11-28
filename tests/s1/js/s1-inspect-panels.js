/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later
*/

// AeroDock S1 — enumerate Plasma panels through the official scripting
// API (https://develop.kde.org/docs/plasma/scripting/api).
//
// Run via tests/s1/s1-eval.sh (DBus org.kde.PlasmaShell.evaluateScript),
// or paste into plasma-interactiveconsole. Every print() line is tagged
// [AERODOCK-S1] so it can be grepped from the plasmashell journal.

print("[AERODOCK-S1] applicationVersion=" + applicationVersion);
print("[AERODOCK-S1] scriptingVersion=" + scriptingVersion);
print("[AERODOCK-S1] screenCount=" + screenCount);
print("[AERODOCK-S1] knownPanelTypes includes org.aerodock.panel: "
      + (knownPanelTypes.indexOf("org.aerodock.panel") >= 0 ? "YES" : "NO"));
print("[AERODOCK-S1] panelIds=" + panelIds);

var ps = panels();
print("[AERODOCK-S1] panels().length=" + ps.length);

for (var i = 0; i < ps.length; ++i) {
    var p = ps[i];
    print("[AERODOCK-S1] panel id=" + p.id
          + " type=" + p.type
          + " screen=" + p.screen
          + " location=" + p.location
          + " height=" + p.height
          + " hiding=" + p.hiding
          + " widgets=" + p.widgets().length);
}

print("[AERODOCK-S1] inspect done");
