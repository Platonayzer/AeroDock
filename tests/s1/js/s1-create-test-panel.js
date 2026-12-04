/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later
*/

// AeroDock S1 — create ONE additional org.aerodock.panel test instance.
// This is the same creation path the "Add Panel" menu uses internally
// (ShellCorona::addPanel -> new PanelView -> ContainmentItem loaded
// from the installed package).
//
// RECORD the printed id: the removal test
//     tests/s1/s1-remove-test-panel.sh <id>
// removes exactly this instance later. Do not run this twice without
// removing the previous test instance first.

var before = panels().length;

var p = new Panel("org.aerodock.panel");

print("[AERODOCK-S1] CREATED test panel id=" + p.id
      + " type=" + p.type
      + " screen=" + p.screen
      + " location=" + p.location
      + " (panels before=" + before
      + ", after=" + panels().length + ")");

print("[AERODOCK-S1] TO REMOVE THIS INSTANCE LATER RUN:");
print("[AERODOCK-S1]   tests/s1/s1-remove-test-panel.sh " + p.id);
