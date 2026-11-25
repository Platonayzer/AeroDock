/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-2.0-or-later
*/

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts

import org.kde.kirigami as Kirigami

QQC2.Pane {
    id: root

    // P1 configuration page. The cfg_<key> property convention is the
    // verified Plasma pattern (libplasma "config" example, upstream
    // taskmanager ConfigAppearance.qml). Types must match main.xml:
    // themeMode is a String (auto/light/dark/fixed), backgroundColor a
    // Color, the rest Int.

    property alias cfg_iconSize: iconSizeField.value
    property alias cfg_iconSpacing: iconSpacingField.value
    property alias cfg_backgroundOpacity: backgroundOpacityField.value
    property alias cfg_cornerRadius: cornerRadiusField.value
    property string cfg_themeMode: "auto"
    property color cfg_backgroundColor: "#2a2a35"

    Kirigami.FormLayout {
        anchors.fill: parent

        QQC2.SpinBox {
            id: iconSizeField
            Kirigami.FormData.label: i18nc("@label:spinbox", "Icon size (px):")
            from: 16
            to: 128
        }

        QQC2.SpinBox {
            id: iconSpacingField
            Kirigami.FormData.label: i18nc("@label:spinbox", "Icon spacing (px):")
            from: 0
            to: 64
        }

        QQC2.SpinBox {
            id: backgroundOpacityField
            Kirigami.FormData.label: i18nc("@label:spinbox", "Background opacity (%):")
            from: 0
            to: 100
        }

        QQC2.SpinBox {
            id: cornerRadiusField
            Kirigami.FormData.label: i18nc("@label:spinbox", "Corner radius (px):")
            from: 0
            to: 48
        }

        QQC2.ButtonGroup {
            id: themeModeGroup
        }

        QQC2.RadioButton {
            Kirigami.FormData.label: i18nc("@label:radio", "Background color:")
            text: i18nc("@option:radio", "Follow the Plasma theme")
            QQC2.ButtonGroup.group: themeModeGroup
            checked: root.cfg_themeMode === "auto"
            onToggled: root.cfg_themeMode = "auto"
        }
        QQC2.RadioButton {
            text: i18nc("@option:radio", "Light")
            QQC2.ButtonGroup.group: themeModeGroup
            checked: root.cfg_themeMode === "light"
            onToggled: root.cfg_themeMode = "light"
        }
        QQC2.RadioButton {
            text: i18nc("@option:radio", "Dark")
            QQC2.ButtonGroup.group: themeModeGroup
            checked: root.cfg_themeMode === "dark"
            onToggled: root.cfg_themeMode = "dark"
        }
        QQC2.RadioButton {
            id: fixedThemeButton
            text: i18nc("@option:radio", "Custom color")
            QQC2.ButtonGroup.group: themeModeGroup
            checked: root.cfg_themeMode === "fixed"
            onToggled: root.cfg_themeMode = "fixed"
        }

        ColumnLayout {
            Kirigami.FormData.label: i18nc("@label", "Custom color:")
            visible: fixedThemeButton.checked
            QQC2.Button {
                text: i18nc("@action:button", "Pick background color…")
                icon.name: "color-picker"
                onClicked: colorDialog.open()
            }
        }
    }

    QQC2.ColorDialog {
        id: colorDialog
        title: i18nc("@title:window", "Pick a custom background color")
        selectedColor: root.cfg_backgroundColor
        onAccepted: root.cfg_backgroundColor = selectedColor
    }
}
