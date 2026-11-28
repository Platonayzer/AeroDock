#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AeroDock S1.6 — safe removal of ONE AeroDock panel instance
# (task §10). Usage:
#
#     s1-remove-test-panel.sh <containment-id>
#
# Safety guard: before touching anything, the script verifies through
# kreadconfig6 that [Containments][<id>] in the Plasma layout file
# really holds plugin=org.aerodock.panel. It REFUSES to remove
# anything else (standard Plasma panels never pass this guard).
# The package stays installed; other panels are not affected.
#
# Output: tests/s1/results/s1-remove-<id>.txt

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RESULTS_DIR="${S1_RESULTS_DIR:-$SCRIPT_DIR/results}"
mkdir -p "$RESULTS_DIR"

id="${1:-}"
case "$id" in
    ''|*[!0-9]*)
        echo "usage: $0 <numeric containment id>" >&2
        echo "       (the id printed by s1-create-test-panel.sh / s1-list-panels.sh)" >&2
        exit 2
        ;;
esac

CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
appletsrc="$CONFIG_DIR/plasma-org.kde.plasma.desktop-appletsrc"
out="$RESULTS_DIR/s1-remove-$id.txt"

# --- guard: only org.aerodock.panel containments may ever be removed ---
plugin="$(kreadconfig6 --file "$appletsrc" \
              --group Containments --group "$id" --key plugin 2>/dev/null || true)"

if [ "$plugin" != "org.aerodock.panel" ]; then
    echo "REFUSED: [Containments][$id] has plugin '${plugin:-<none>}'" >&2
    echo "         (expected org.aerodock.panel). This script only removes" >&2
    echo "         AeroDock test instances — nothing was touched." >&2
    exit 1
fi

echo "Guard OK: [Containments][$id] plugin=org.aerodock.panel"
echo "Removing containment $id (the AeroDock test panel) ..."

# --- substitute the verified id into the JS template and run it ---
tmp_js="$(mktemp /tmp/aerodock-s1-remove.XXXXXX.js)"
trap 'rm -f "$tmp_js"' EXIT
sed "s/__PANEL_ID__/$id/g" "$SCRIPT_DIR/js/s1-remove-test-panel.js" > "$tmp_js"
if ! bash "$SCRIPT_DIR/s1-eval.sh" "$tmp_js" | tee "$out"; then
    echo "evaluateScript FAILED — the panel was probably NOT removed (DBus error)." | tee -a "$out"
fi

# --- verify the config no longer holds the instance ---
sleep 2
plugin_after="$(kreadconfig6 --file "$appletsrc" \
                    --group Containments --group "$id" --key plugin 2>/dev/null || true)"
echo
if [ -z "$plugin_after" ]; then
    echo "Config check: [Containments][$id] is gone from appletsrc — clean removal."
else
    echo "Config check: [Containments][$id] still present ('$plugin_after')."
    echo "Plasma may save the layout with a short delay — re-run"
    echo "tests/s1/s1-list-panels.sh in a few seconds and check again."
fi | tee -a "$out"

echo
echo "Panels AFTER removal (other panels must be unchanged):"
if ! bash "$SCRIPT_DIR/s1-eval.sh" "$SCRIPT_DIR/js/s1-inspect-panels.js" | tee -a "$out"; then
    echo "(enumeration FAILED — check the DBus messages above; the removal itself"
    echo " may still have succeeded: verify visually and with s1-list-panels.sh)"
fi

echo
echo "[s1-remove] Saved: $out"
echo "[s1-remove] The PACKAGE is still installed; a new instance can be"
echo "[s1-remove] created at any time (Add Panel menu, or s1-create-test-panel.sh)."
