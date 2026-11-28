#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AeroDock S1.2 / S1.3 — enumerate Plasma panels from two independent
# sources (task §6/§7):
#
#   1) runtime truth: the Plasma scripting API — panels(), their type
#      (plugin id), screen, location, and whether Plasma lists
#      org.aerodock.panel as a creatable panel type (knownPanelTypes);
#   2) registration truth: ~/.config/plasma-org.kde.plasma.desktop-appletsrc
#      containments with plugin=org.aerodock.panel, plus their
#      [PlasmaViews][Panel N] geometry groups in ~/.config/plasmashellrc
#      (written by PanelView — strong evidence a native PanelView
#      exists for the containment).
#
# Read-only: changes nothing.
# Output: tests/s1/results/s1-panels-runtime.txt, s1-containments.txt

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RESULTS_DIR="${S1_RESULTS_DIR:-$SCRIPT_DIR/results}"
mkdir -p "$RESULTS_DIR"

CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
appletsrc="$CONFIG_DIR/plasma-org.kde.plasma.desktop-appletsrc"
plasmashellrc="$CONFIG_DIR/plasmashellrc"

echo "== [1] Runtime enumeration (Plasma scripting API via DBus) =="
if ! bash "$SCRIPT_DIR/s1-eval.sh" "$SCRIPT_DIR/js/s1-inspect-panels.js" \
        | tee "$RESULTS_DIR/s1-panels-runtime.txt"; then
    echo "(runtime enumeration FAILED — see the s1-eval messages above;"
    echo " continuing with the configuration-only evidence below)"
fi

echo
echo "== [2] Configuration registry (plasma-org.kde.plasma.desktop-appletsrc) =="
if [ -f "$appletsrc" ]; then
    awk '
        /^\[Containments\]\[[0-9]+\]$/ { sec = $0; insec = 1; next }
        /^\[/                         { insec = 0 }
        insec && /^(plugin|location|lastScreen|formFactor)=/ { print sec "  " $0 }
    ' "$appletsrc" | tee "$RESULTS_DIR/s1-containments.txt"
else
    echo "(appletsrc not found: $appletsrc)" | tee "$RESULTS_DIR/s1-containments.txt"
fi

echo
echo "== [3] AeroDock panel instances (config) and their PanelView geometry groups =="
aero_ids="$(awk '
    /^\[Containments\]\[[0-9]+\]$/ { sec = $0 }
    /^plugin=org\.aerodock\.panel$/ { print sec }
' "$appletsrc" 2>/dev/null | grep -o '[0-9][0-9]*' || true)"

if [ -z "$aero_ids" ]; then
    echo "(no org.aerodock.panel containment found in appletsrc)"
else
    for id in $aero_ids; do
        echo
        echo "AeroDock containment id=$id:"
        echo "  appletsrc group: [Containments][$id]"
        if [ -f "$plasmashellrc" ]; then
            views="$(awk -v id="$id" '
                BEGIN { pat = "^\\[PlasmaViews\\]\\[Panel " id "\\]" }
                /^\[PlasmaViews\]\[Panel/ { keep = ($0 ~ pat) }
                /^\[Defaults\]/          { keep = 0 }
                keep { print }
            ' "$plasmashellrc")"
            if [ -n "$views" ]; then
                echo "  PanelView geometry group(s) in plasmashellrc:"
                echo "$views" | sed 's/^/    /'
            else
                echo "  (no [PlasmaViews][Panel $id] group in plasmashellrc yet —"
                echo "   the view may still use [Defaults], or geometry not saved)"
            fi
        else
            echo "  (plasmashellrc not found: $plasmashellrc)"
        fi
    done
fi

echo
echo "[s1-list] Saved: $RESULTS_DIR/s1-panels-runtime.txt, $RESULTS_DIR/s1-containments.txt"
