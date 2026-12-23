/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later
*/

// AeroDock S4.1 — one dock instance per screen (the multi-monitor
// approach of the S4.0 research § 4.9, option 1 [RECOMMENDED]:
// per-screen native panels, one TasksModel per containment — each
// instance therefore has its OWN pinned-launcher list by architecture;
// no list is ever shared between instances).
//
// Behaviour (idempotent, run it as many times as you like):
//   * screens that already host an org.aerodock.panel instance: the
//     S2 geometry is RE-ASSERTED on the existing panel (the runtime-fix
//     lesson of the S2 kit: setters applied while the view exists take
//     effect immediately);
//   * screens without an AeroDock panel: a NEW one is created there,
//     preconfigured with the S2 geometry defaults;
//   * nothing is ever removed; removal stays with the guarded S1 kit
//     (tests/s1/s1-remove-test-panel.sh <id>, one call per instance).
//
// Scripting-API values: p.location / p.alignment / p.lengthMode /
// p.floating / p.hiding / p.height are the verified S2-kit values
// (plasma-workspace shell/scripting/panel.cpp; see
// tests/s2/js/s2-create-dock.js). p.screen (read) is verified by the
// S1 kit (tests/s1/js/s1-inspect-panels.js, run on target). screens()
// and the p.screen WRITE are documented by the official scripting API
// (https://develop.kde.org/docs/plasma/scripting/api) but are
// exercised for the first time by THIS kit — the whole row is
// NOT TESTED until executed on the target machine (tests/s4.1/README
// row W9), and every line printed below carries the [AERODOCK-S4.1]
// tag so the journal records exactly what applied and what did not.

var screenIds = [];
if (typeof screens === "function") {
    screenIds = screens();
    print("[AERODOCK-S4.1] screens() = " + screenIds);
} else {
    // Fallback for shells without screens(): the S1-verified
    // screenCount global. Screen ids are then assumed 0..count-1
    // (true on single-GPU X11/Wayland setups; NOT verified here).
    for (var i = 0; i < screenCount; ++i) {
        screenIds.push(i);
    }
    print("[AERODOCK-S4.1] screens() unavailable; screenCount fallback = "
          + screenIds);
}
if (screenIds.length === 0) {
    print("[AERODOCK-S4.1] REFUSED: no screens reported by the scripting "
          + "API — nothing created, nothing changed.");
} else {
    // Existing AeroDock instances per screen (p.screen read: verified
    // S1 pattern). Re-run safe: an instance on a screen is configured,
    // never duplicated.
    var existing = panels();
    var byScreen = {};
    for (var e = 0; e < existing.length; ++e) {
        if (existing[e].type === "org.aerodock.panel") {
            var sid = existing[e].screen;
            byScreen[sid] = (byScreen[sid] || 0) + 1;
        }
    }
    var summary = "";
    for (var key in byScreen) {
        summary += (summary.length ? ", " : "") + key + "x" + byScreen[key];
    }
    print("[AERODOCK-S4.1] existing org.aerodock.panel instances: "
          + (summary.length ? summary : "none"));

    for (var s = 0; s < screenIds.length; ++s) {
        var id = screenIds[s];

        if (byScreen[id]) {
            // Screen already hosts a dock: re-assert the S2 geometry on
            // the existing instance (the s2-configure-geometry.js
            // pattern — but per-panel, because the S2 script refuses
            // the multi-instance case by design).
            for (var c = 0; c < existing.length; ++c) {
                var p = existing[c];
                if (p.type !== "org.aerodock.panel" || p.screen !== id) {
                    continue;
                }
                p.location = "bottom";
                p.alignment = "center";
                p.lengthMode = "fit";
                p.floating = true;
                p.hiding = "none";
                print("[AERODOCK-S4.1] RE-ASSERTED screen=" + id
                      + " panel id=" + p.id
                      + " (lengthMode=" + p.lengthMode
                      + " alignment=" + p.alignment + ")");
            }
            continue;
        }

        var np = new Panel("org.aerodock.panel");
        np.screen = id;          // documented API; first exercised here
        np.location = "bottom";
        np.alignment = "center";
        np.lengthMode = "fit";
        np.floating = true;
        np.hiding = "none";
        np.height = 64;

        print("[AERODOCK-S4.1] CREATED screen=" + id
              + " panel id=" + np.id
              + " type=" + np.type
              + " screen=" + np.screen
              + " location=" + np.location
              + " alignment=" + np.alignment
              + " lengthMode=" + np.lengthMode
              + " floating=" + np.floating
              + " hiding=" + np.hiding);
        print("[AERODOCK-S4.1] NOTE (S2 runtime-fix lesson): properties set"
              + " at creation time are written to the config the PanelView"
              + " restore() reads; re-run this script once the panel is"
              + " visible to re-assert them on the live view.");
    }

    print("[AERODOCK-S4.1] Per-instance pin lists are INDEPENDENT by"
          + " architecture (one KConfig XT [Pinned] group per containment);"
          + " seed each instance separately via"
          + " tests/s3.1/s3.1-seed-pinned.sh.");
    print("[AERODOCK-S4.1] TO REMOVE ONE INSTANCE LATER RUN:"
          + " tests/s1/s1-remove-test-panel.sh <id>");
    print("[AERODOCK-S4.1] multi-screen pass done");
}
