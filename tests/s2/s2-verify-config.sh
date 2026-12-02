#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AeroDock S2 — verify the applied geometry from TWO independent
# sources (task §11):
#
#   1) runtime truth: the scripting API (panels()/properties — the
#      values Plasma actually uses right now);
#   2) persistence truth: the [PlasmaViews][Panel N] group of the
#      AeroDock containment id in plasmashellrc (panelLengthMode,
#      alignment, floating, panelVisibility), read via kreadconfig6.
#
# Read-only: changes nothing.
# Output: tests/s2/results/s2-verify.txt

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RESULTS_DIR="${S2_RESULTS_DIR:-$SCRIPT_DIR/results}"
mkdir -p "$RESULTS_DIR"
out="$RESULTS_DIR/s2-verify.txt"

CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
appletsrc="$CONFIG_DIR/plasma-org.kde.plasma.desktop-appletsrc"
plasmashellrc="$CONFIG_DIR/plasmashellrc"

{
    echo "AeroDock S2 — geometry verification"
    echo "kit version: S2-KIT-V3 (2026-12-02) — if you see no version line,"
    echo "             you are running an OLD kit; re-download fulltree.zip"
    echo "date: $(date -Is)"
    echo

    echo "=== [1] Runtime (Plasma scripting API) ==="
    bash "$SCRIPT_DIR/s2-eval.sh" "$SCRIPT_DIR/js/s2-inspect-geometry.js"

    echo
    echo "=== [2] Persisted geometry (plasmashellrc [PlasmaViews][Panel N]) ==="
    # Find the containment ids of AeroDock panels in the layout file.
    aerodock_ids="$(awk -F= '
        /^\[Containments\]\[[0-9]+\]/ { group = $0 }
        /^plugin\=/ && $2 == "org.aerodock.panel" {
            gsub(/^\[Containments\]\[|\]$/, "", group)
            print group
        }' "$appletsrc" 2>/dev/null || true)"

    if [ -z "$aerodock_ids" ]; then
        echo "!! no org.aerodock.panel containment found in $appletsrc"
    else
        for id in $aerodock_ids; do
            echo "--- Panel $id (containment $id) ---"
            for key in panelLengthMode alignment floating panelVisibility; do
                val="$(kreadconfig6 --file "$plasmashellrc" \
                          --group PlasmaViews --group "Panel $id" \
                          --key "$key" 2>/dev/null || true)"
                echo "  $key = ${val:-(not written yet — Plasma still uses the default)}"
            done
            # RUNTIME FIX check: the window thickness lives in [Defaults]
            # (written by the scripting `height` setter via
            # PanelView::setThickness; panelview.cpp:272-281).
            tval="$(kreadconfig6 --file "$plasmashellrc" \
                       --group PlasmaViews --group "Panel $id" --group Defaults \
                       --key thickness 2>/dev/null || true)"
            echo "  thickness ([Defaults]) = ${tval:-(not written — the window uses the Plasma default; run s2-configure-geometry.sh)}"
        done
        echo
        echo "Expected values (plasma-workspace enum encoding):"
        echo "  panelLengthMode = 1 (FitContent)   alignment = 4 (AlignCenter)"
        echo "  floating = 1 (true)                panelVisibility = 0 (NormalPanel)"
        echo "  thickness = 64 (target: 48px tiles + 2 * 8 margin; S2-KIT-V3"
        echo "               tiles are adaptive — a different thickness"
        echo "               rescales them instead of clipping)"
        echo
        echo "Screen-resolution groups ([PlasmaViews][Panel N][HorizontalXXX]) may"
        echo "additionally hold per-resolution thickness/length entries."
    fi
} | tee "$out"

echo
echo "[s2-verify] Evidence saved to $out"
echo "[s2-verify] Compare section [1] with: location=bottom alignment=center"
echo "[s2-verify]   lengthMode=fit floating=true hiding=none height=64"
echo "[s2-verify] If lengthMode=fill or the window spans the whole screen:"
echo "[s2-verify]   the geometry was applied before the panel view existed."
echo "[s2-verify]   Re-run: bash tests/s2/s2-configure-geometry.sh"
