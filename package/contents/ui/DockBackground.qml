/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-2.0-or-later
*/

import QtQuick

import org.kde.kirigami as Kirigami
import org.kde.plasma.plasmoid

Rectangle {
    id: root

    // Floating dock background: a plain rounded rectangle with theme-aware
    // translucency. Blur and shadows are deliberately deferred to P5 (see
    // docs/01-research.md R-03: per-applet blur inside a panel may need
    // theme cooperation; a solid fallback is the documented safe path).

    readonly property int opacityPercent: Math.max(0, Math.min(100,
        Plasmoid.configuration.backgroundOpacity))

    function withAlpha(base: color, alpha: real): color {
        return Qt.rgba(base.r, base.g, base.b, alpha);
    }

    readonly property color baseColor: {
        switch (Plasmoid.configuration.themeMode) {
        case "light":
            return "#eff0f2";
        case "dark":
            return "#1b1d24";
        case "fixed":
            return Plasmoid.configuration.backgroundColor;
        default:
            // "auto": follow the active Plasma color scheme (light and dark
            // themes are both covered by this branch).
            return Kirigami.Theme.backgroundColor;
        }
    }

    color: withAlpha(baseColor, opacityPercent / 100)

    radius: Math.min(Math.max(0, Plasmoid.configuration.cornerRadius), height / 2)

    // Subtle outline so the dock reads as "floating" on any wallpaper.
    border.width: 1
    border.color: withAlpha(Kirigami.Theme.textColor, 0.15)
}
