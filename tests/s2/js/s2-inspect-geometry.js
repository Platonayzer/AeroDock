/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later
*/

// AeroDock S2 — geometry evidence: enumerate every panel and dump the
// geometry-relevant scripting properties (task §11 verification).
//
// Read-only: changes nothing. The [AERODOCK-S2] tagged lines land in
// the plasmashell journal and are shown by s2-eval.sh directly.

print("[AERODOCK-S2] applicationVersion=" + applicationVersion);
print("[AERODOCK-S2] screenCount=" + screenCount);

var ps = panels();
print("[AERODOCK-S2] panels().length=" + ps.length);

for (var i = 0; i < ps.length; ++i) {
    var p = ps[i];
    print("[AERODOCK-S2] panel id=" + p.id
          + " type=" + p.type
          + " location=" + p.location
          + " alignment=" + p.alignment
          + " lengthMode=" + p.lengthMode
          + " floating=" + p.floating
          + " hiding=" + p.hiding
          + " height=" + p.height
          + " length=" + p.length
          + " screen=" + p.screen);
}

print("[AERODOCK-S2] inspect done — AeroDock lines expected: location=bottom "
      + "alignment=center lengthMode=fit floating=true hiding=none height=64");
