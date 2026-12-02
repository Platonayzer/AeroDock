/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later

    AeroDock — Panel containment UI (stage S2: dock geometry).
    Kit version: S2-KIT-V3 (2026-12-02, adaptive placeholder tiles).

    The containment keeps the S0 contract (root type ContainmentItem,
    package org.aerodock.panel, type Panel) and adds the S2 geometry
    model:

      * the native PanelView window is made compact and centered by the
        panel scripting configuration (tests/s2/s2-configure-geometry),
        NOT from QML — Plasma owns the window;
      * this QML only reports the desired content length through
        Layout.preferredWidth (horizontal) / Layout.preferredHeight
        (vertical). views/Panel.qml of the shell package forwards that
        value to PanelView.length, and with lengthMode "fit" the window
        hugs the content;
      * Layout.fillWidth/fillHeight are set EXPLICITLY to false: when they
        evaluate truthy, views/Panel.qml of the shell package feeds the
        full screen size into panel.length instead of the preferred size
        (verified in plasma-desktop 6.8.3 views/Panel.qml:275-304; the
        stock panel does the same explicit-boolean pattern);
      * the background is drawn here (rounded, translucent) and the
        system panel background is disabled via
        Plasmoid.backgroundHints: NoBackground — the standard
        FrameSvg background then gets an empty imagePath in the shell
        Panel.qml;
      * content is a temporary placeholder row (S2.3) that will be
        replaced by the libtaskmanager-based view in S3. The placeholder
        tiles are ADAPTIVE (S2-KIT-V3): their edge is derived from the
        current panel thickness and clamped to placeholderMaxSize, so
        they can never stick out of the capsule, whatever thickness
        Plasma gives the window (user report 2026-12-02: with a fixed
        48px edge the tiles overflowed a thinner panel and a wider
        panel just covered them).

    Sizing model (horizontal panel, the S2 target):
        tileEdge             = clamp(thickness - 2*internalMargin, 8, 48)
        Layout.preferredWidth  = row.implicitWidth + 2 * internalMargin
        Layout.preferredHeight = tileEdge + 2 * internalMargin
        window thickness     = panel.thickness (set by Plasma via the
                               scripting `height` property / the
                               [Defaults] config; the QML only reports
                               the content height it needs).

    There is no circular dependency: the tile edge reads the window
    thickness (owned by Plasma) but only to shrink the content so it
    FITS; the row implicit size derives only from its children; the
    window length derives from preferredWidth; the background and the
    row are anchored to the containment size, which is driven by the
    window. Making the panel thicker grows the tiles toward the 48px
    cap; making it thinner shrinks them instead of clipping.
*/

import QtQuick
import QtQuick.Layouts

import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid

ContainmentItem {
    id: root

    // ---- System panel background OFF (S2.4) ------------------------------
    // NoBackground makes the shell Panel.qml use an empty imagePath for
    // every panel-background FrameSvg (verified: views/Panel.qml:155-180),
    // so only the dock's own rounded rectangle is visible.
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    // ---- Orientation (S2.6) ------------------------------------------------
    // Single place where orientation-dependent sizing is decided. The
    // dock UI itself stays horizontal; a vertical edge still renders
    // (icons in a column) so nothing breaks if Plasma ever places the
    // containment on a side edge, but no vertical-mode polish is done.
    readonly property bool verticalPanel: Plasmoid.formFactor === PlasmaCore.Types.Vertical

    // ---- Appearance constants (S2.4) --------------------------------------
    // A small, explicit set of constants; user-facing configuration
    // arrives with the S4 design pass.
    readonly property int internalMargin: Math.round(Kirigami.Units.smallSpacing) + 4 // padding inside the dock background
    readonly property int placeholderMaxSize: 48         // S2.3 tile edge upper bound (target size)
    readonly property int placeholderSpacing: Math.round(Kirigami.Units.smallSpacing) // S2.3 test tile gap
    readonly property int placeholderCount: 5            // S2.3 test tile count (edit to verify dynamic width)
    readonly property color dockBackgroundColor: "#1b1d24" // neutral dark gray
    readonly property int dockBackgroundOpacity: 78       // percent
    readonly property int dockCornerRadius: 16             // px

    // ---- Adaptive tile edge (S2-KIT-V3, user report 2026-12-02) -------------
    // The tile size follows the panel THICKNESS axis instead of being a
    // fixed 48px: whatever thickness Plasma gives the window right now,
    // the tiles fit inside the capsule with internalMargin on both
    // sides, growing toward placeholderMaxSize when the user makes the
    // panel thicker (e.g. via the S2 kit height=64) and shrinking when
    // it is thinner. Math.max floors the value so a zero-height window
    // during startup cannot produce a negative edge.
    readonly property real tileEdge: {
        var available = (verticalPanel ? root.width : root.height)
                        - 2 * internalMargin;
        return Math.max(8, Math.min(placeholderMaxSize, available));
    }

    // ---- Sizing (S2.2) ------------------------------------------------------
    // Preferred LENGTH along the panel axis: content + both internal
    // margins. Never derived from the window/screen — no fixed
    // screen-width assumptions, no feedback loop.
    //
    // RUNTIME FIX (S2 post-acceptance, 2026-11-29): fillWidth/fillHeight
    // are now set EXPLICITLY to false. Merely leaving them unset was not
    // enough: views/Panel.qml:293-300 forwards the full screen width into
    // panel.length whenever Layout.fillWidth evaluates truthy, and the
    // stock panel also computes it as an explicit boolean binding
    // (containments/panel/main.qml:29-34). An explicit false keeps the
    // preferred-size path active in every ordering of the Plasma
    // startup/restore sequence.
    //
    // On the thickness axis the containment reports the content that
    // FITS the current window (tileEdge + both margins). The window
    // thickness itself is owned by Plasma — set via the scripting
    // `height` property / [Defaults] config, NOT from QML.
    Layout.fillWidth: false
    Layout.fillHeight: false
    Layout.preferredWidth: verticalPanel
        ? root.tileEdge + 2 * internalMargin // thickness axis; Plasma decides the real window thickness
        : dockRow.implicitWidth + 2 * internalMargin
    Layout.preferredHeight: verticalPanel
        ? dockRow.implicitHeight + 2 * internalMargin
        : root.tileEdge + 2 * internalMargin // content that fits; Plasma decides the window thickness

    // ---- Own background (S2.4) ----------------------------------------------
    // Independent geometry: fills the containment item. The native
    // floating margin (the gap between the window and the screen edge)
    // lives OUTSIDE this item and is managed by Plasma (PanelView
    // floating paddings, 8 px by default).
    Rectangle {
        id: dockBackground

        anchors.fill: parent

        radius: Math.min(root.dockCornerRadius, Math.min(width, height) / 2)
        color: Qt.rgba(root.dockBackgroundColor.r,
                       root.dockBackgroundColor.g,
                       root.dockBackgroundColor.b,
                       root.dockBackgroundOpacity / 100)
        // Subtle outline so the translucent surface reads on any wallpaper.
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, 0.12)
    }

    // ---- Temporary test content (S2.3) ---------------------------------------
    // A neutral placeholder row standing in for the future task icons.
    // Deliberately dumb: rounded tiles, no TaskManager, no launchers, no
    // window tracking. Replace this Row (and only this Row) with the
    // libtaskmanager view in S3.
    //
    // RUNTIME FIX (S2-KIT-V3, 2026-12-02): this is a plain centered Row,
    // NOT an anchors.fill RowLayout. Qt Layouts distribute extra width
    // evenly across cells, which scattered the fixed 48px tiles across
    // a too-wide window (measured tile-center step 267px on the first
    // acceptance screenshot); the centered Row never stretches its
    // children — whatever width the window has, the tiles stay packed
    // in the middle at their adaptive size.
    Row {
        id: dockRow

        anchors.centerIn: parent
        spacing: root.placeholderSpacing

        Repeater {
            model: root.placeholderCount

            delegate: Rectangle {
                id: placeholderTile

                required property int index

                width: root.tileEdge
                height: root.tileEdge

                radius: Math.min(width, height) / 4
                color: Qt.rgba(1, 1, 1, 0.06 + 0.05 * (index % 3))

                Rectangle {
                    anchors.centerIn: parent
                    width: Math.round(parent.width * 0.5)
                    height: width
                    radius: width / 2
                    color: Qt.rgba(1, 1, 1, 0.25)
                }
            }
        }
    }
}
