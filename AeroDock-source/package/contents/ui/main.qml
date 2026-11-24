/*
    AeroDock — P0 skeleton (Research and Architecture stage).

    This is a deliberately minimal, loadable Plasma 6 plasmoid root.
    It verifies the packaging and API baseline chosen in
    docs/01-research.md:

      * root object is a PlasmoidItem (required in Plasma 6);
      * org.kde.plasma.plasmoid / org.kde.plasma.core imports without
        version numbers (Qt 6 / KF6 style);
      * TasksModel from org.kde.taskmanager is instantiated with the
        verified property names, but NOT yet rendered — P1 will add the
        dock layout. Keeping the model in the skeleton proves the
        TaskManager QML module resolves on the target system.

    SPDX-License-Identifier: GPL-2.0-or-later
*/

import QtQuick
import QtQuick.Layouts

import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami
import org.kde.taskmanager as TaskManager

PlasmoidItem {
    id: root

    // ------------------------------------------------------------------
    // Task data (P0: instantiated and counted, rendered in P1)
    // ------------------------------------------------------------------
    TaskManager.TasksModel {
        id: tasksModel

        // Filtering is wired to configuration keys declared in
        // contents/config/main.xml; defaults chosen for the dock
        // use case (all desktops, no grouping yet — P2/P3 topics).
        filterByVirtualDesktop: Plasmoid.configuration.desktopFilterMode === 1
        filterByScreen: false
        filterByActivity: false
    }

    // ------------------------------------------------------------------
    // Representations
    // ------------------------------------------------------------------
    preferredRepresentation: fullRepresentation

    fullRepresentation: Item {
        id: dockRoot

        Layout.minimumWidth: Kirigami.Units.iconSizes.large
        Layout.minimumHeight: Kirigami.Units.iconSizes.large
        Layout.preferredWidth: dockRow.implicitWidth
        Layout.preferredHeight: Kirigami.Units.iconSizes.large + Kirigami.Units.gridUnit

        Row {
            id: dockRow
            anchors.centerIn: parent
            spacing: Kirigami.Units.smallSpacing

            Repeater {
                model: tasksModel

                delegate: Kirigami.Icon {
                    required property var model
                    width: Kirigami.Units.iconSizes.large
                    height: width
                    source: model.decoration
                    opacity: model.IsActive ? 1.0 : 0.85
                }
            }
        }

        PlasmaCore.ToolTipArea {
            anchors.fill: parent
            mainText: i18n("AeroDock")
            subText: i18np("%1 task", "%1 tasks", tasksModel.count)
        }
    }
}
