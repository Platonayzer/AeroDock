/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-2.0-or-later
*/

import QtQuick

import org.kde.kirigami as Kirigami

Rectangle {
    id: root

    // ---- Inputs (supplied by the host; no Plasmoid access) -------------------
    // Appearance values are passed in explicitly since P1.1 (TD-010) so the
    // background can be hosted by any container, not only by the applet
    // root. Defaults mirror the KConfig XT schema (contents/config/main.xml).
    property int backgroundOpacity: 75   // percent, 0..100
    property int cornerRadius: 12        // px, 0..48
    property string themeMode: "auto"    // auto | light | dark | fixed
    property color backgroundColor: "#2a2a35"

    // Floating dock background: a plain rounded rectangle with theme-aware
    // translucency. Blur and shadows are deliberately deferred to P5 (see
    // docs/01-research.md R-03: per-applet blur inside a panel may need
    // theme cooperation; a solid fallback is the documented safe path).

    function withAlpha(base: color, alpha: real): color {
        return Qt.rgba(base.r, base.g, base.b, alpha);
    }

    readonly property color baseColor: {
        switch (root.themeMode) {
        case "light":
            return "#eff0f2";
        case "dark":
            return "#1b1d24";
        case "fixed":
            return root.backgroundColor;
        default:
            // "auto": follow the active Plasma color scheme (light and dark
            // themes are both covered by this branch).
            return Kirigami.Theme.backgroundColor;
        }
    }

    color: withAlpha(baseColor,
        Math.max(0, Math.min(100, root.backgroundOpacity)) / 100)

    radius: Math.min(Math.max(0, root.cornerRadius), height / 2)

    // Subtle outline so the dock reads as "floating" on any wallpaper.
    border.width: 1
    border.color: withAlpha(Kirigami.Theme.textColor, 0.15)
}
