/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later

    AeroDock — TaskIcon: the visual representation of one task-model row.

    Adapted from the on-target-proven P1 DockIcon (same icon / running
    dot / startup-spinner shape; S3_IMPLEMENTATION_PLAN § 10.3, § 14
    S3.2). This is a pure leaf component: the delegate site in main.qml
    extracts the model roles and passes plain properties in; TaskIcon
    never touches the model, Plasmoid or any Repeater internals (the
    TD-010 boundary). No models, no timers, no polling, no signal
    handlers of its own — every visual below is a plain binding on the
    properties above, so state changes ride the model's own change
    notifications and cost nothing while idle.

    Row-type semantics (role spellings verified in plasma-workspace 6.8:
    the enum keys ARE the QML role names, abstracttasksmodel.cpp:20-31;
    group parents synthesize IsGroupParent/ChildCount and pass every
    other role through to the first child, taskgroupingproxymodel.cpp:
    644-693, 777):

      launcher row : isLauncher                → icon only
      startup row  : isStartup                 → spinner only
      window row   : isWindow && !isLauncher   → icon + running dot
      group row    : isGroupParent (childCount ≥ 2, isWindow true via
                     the first child)          → icon + running dot + badge

    State indicators (plan § 10.3, restrained by design so they never
    dominate the icons):

      isActive             → subtle themed highlight behind the icon
      isMinimized          → icon dimmed to 55 % opacity
      isDemandingAttention → the running dot becomes a wider bar in the
                             theme's attention color (still static)
      isGroupParent        → small child-count badge, top-right

    Deliberately absent in S3.2 (later stages): every mouse/tap handler
    and hover feedback (S3.3), tooltips (S3.3), context menus (S3.4),
    group popups (S3.5). The tile is purely visual until then.
*/

import QtQuick

import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents3

Item {
    id: icon

    // ---- Inputs from the delegate site (main.qml) ---------------------------
    // The row's `decoration` role: the already-resolved QIcon (with the
    // icon-name fallback) — exactly what Kirigami.Icon consumes; no
    // .desktop parsing, no theme lookups, no network.
    property var iconSource: ""
    // Accessibility name: the row's AppName, falling back to its title.
    property string appName: ""
    // Row type and state (the row's Is* / ChildCount roles; false/0
    // defaults are part of the verified role surface, so a binding never
    // receives undefined for them).
    property bool isLauncher: false
    property bool isWindow: false
    property bool isStartup: false
    property bool isActive: false
    property bool isMinimized: false
    property bool isDemandingAttention: false
    property bool isGroupParent: false
    property int childCount: 0

    Accessible.name: appName
    // S3.6 runtime correction (2026-12-07, on-target journal evidence):
    // the S3.2 literal "Accessible.Icon" is NOT a member of the QML
    // Accessible role enum — every delegate logged "Unable to assign
    // [undefined] to QAccessible::Role" (TaskIcon.qml:71). The correct
    // member for a task tile is Accessible.Button — exactly what the
    // upstream task manager (Task.qml:186) and the on-target-proven P1
    // DockIcon (package/contents/ui/DockIcon.qml:37) use.
    Accessible.role: Accessible.Button

    // ---- Active window: subtle themed highlight behind the icon -------------
    // Same shape, color and fade P1 used for hover feedback — here bound to
    // the active row state (plan § 10.3). Opacity 0 when inactive; the
    // rectangle stays in the tree (one cheap item), matching the P1 shape.
    Rectangle {
        id: activeHighlight

        anchors.fill: parent

        radius: Math.min(width, height) / 4
        color: Kirigami.Theme.highlightColor
        opacity: icon.isActive ? 0.28 : 0

        Behavior on opacity {
            NumberAnimation {
                duration: Kirigami.Units.shortDuration
                easing.type: Easing.OutCubic
            }
        }
    }

    // ---- The application icon -------------------------------------------------
    // 80 % of the tile edge, centered: Kirigami.Icon preserves the aspect
    // ratio (square source in a square item), and the remaining margin
    // keeps the dot and the badge off the icon. The icon dims while the
    // row is minimized (the restrained distinction of the S3.2 brief).
    Kirigami.Icon {
        id: appIcon

        anchors.centerIn: parent
        width: Math.round(Math.min(icon.width, icon.height) * 0.8)
        height: width
        source: icon.iconSource
        opacity: icon.isMinimized ? 0.55 : 1.0

        Behavior on opacity {
            NumberAnimation {
                duration: Kirigami.Units.shortDuration
                easing.type: Easing.OutCubic
            }
        }
    }

    // ---- Running dot / attention bar ------------------------------------------
    // One element, two states (plan § 10.3 running dot + attention):
    //  - running: a small dot under window/group rows (the P1 pattern; a
    //    group row reports isWindow=true through its first child, so
    //    grouped apps show it too — no misleading indicator);
    //  - demanding attention: the same element widens into a short bar in
    //    the theme's attention color (upstream maps urgency to
    //    neutralTextColor in the pager applet). A static color change —
    //    no blinking, no timers, no extra items.
    Rectangle {
        id: stateIndicator

        visible: icon.isWindow && !icon.isLauncher

        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: Math.max(1, Math.round(icon.height * 0.02))

        width: icon.isDemandingAttention
            ? Math.round(icon.width * 0.4)
            : Math.max(3, Math.round(icon.width / 10))
        height: Math.max(2, Math.round(icon.height / 24))
        radius: height / 2

        color: icon.isDemandingAttention
            ? Kirigami.Theme.neutralTextColor
            : Kirigami.Theme.highlightColor
    }

    // ---- Group badge ------------------------------------------------------------
    // Grouped rows carry a small count badge (plan § 9.5). Visible on group
    // parents only; a group parent always has two or more children (the
    // grouping proxy only forms one for 2+ same-app windows), so the count
    // is always meaningful. No popup, no child list — that is S3.5.
    Rectangle {
        id: groupBadge

        visible: icon.isGroupParent

        anchors.top: parent.top
        anchors.right: parent.right
        anchors.margins: 1

        height: Math.max(11, Math.round(icon.height * 0.26))
        width: badgeLabel.implicitWidth + Math.round(height / 3)
        radius: height / 2
        color: Kirigami.Theme.highlightColor

        Text {
            id: badgeLabel

            anchors.centerIn: parent

            text: icon.childCount
            color: Kirigami.Theme.highlightedTextColor
            font.pixelSize: Math.max(7, Math.round(groupBadge.height * 0.68))
            font.bold: true
        }
    }

    // ---- Startup feedback (lazy; the P1/upstream pattern) ----------------------
    // The busy animation object is instantiated ONLY while the row is a
    // startup entry (plan § 10.3; upstream Task.qml:604-610 does the
    // same), so no animation runs in any non-startup tile.
    Loader {
        anchors.centerIn: parent
        width: Math.min(parent.width, parent.height) * 0.6
        height: width
        active: icon.isStartup
        sourceComponent: PlasmaComponents3.BusyIndicator {
            anchors.fill: parent
        }
    }
}
