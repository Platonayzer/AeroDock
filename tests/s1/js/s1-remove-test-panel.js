/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later
*/

// AeroDock S1 — remove exactly one org.aerodock.panel instance by
// containment id (Applet.remove(): "deletes this panel and all widgets
// inside of it" — scripting API).
//
// The __PANEL_ID__ placeholder is substituted by
// s1-remove-test-panel.sh ONLY AFTER its guard has verified (via
// kreadconfig6) that the containment group [Containments][<id>] in
// plasma-org.kde.plasma.desktop-appletsrc really holds
// plugin=org.aerodock.panel. Standard Plasma panels can never match
// that guard, so they can never be removed by this script.

var id = __PANEL_ID__;
var p = panelById(id);

if (!p) {
    print("[AERODOCK-S1] NOT FOUND panel id=" + id + " (already removed?)");
} else {
    print("[AERODOCK-S1] REMOVING panel id=" + id + " type=" + p.type);
    p.remove();
    print("[AERODOCK-S1] REMOVED panel id=" + id);
}
