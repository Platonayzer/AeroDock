#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AeroDock S4.1 helper — run a Plasma scripting-API JavaScript file
# through the plasmashell DBus scripting interface (same transport as
# tests/s1/s1-eval.sh and tests/s2/s2-eval.sh; duplicated here so the
# S4.1 kit is self-contained next to its scripts):
#
#   service: org.kde.plasmashell
#   path:    /PlasmaShell
#   method:  org.kde.PlasmaShell.evaluateScript(QString)
#
# print() output goes to the plasmashell journal; this helper also
# shows the [AERODOCK-S4.1]-tagged lines produced since the call
# started.
#
# Usage: s4.1-eval.sh <script.js>

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

js_file="${1:-}"
if [ -z "$js_file" ] || [ ! -f "$js_file" ]; then
    echo "usage: $0 <script.js>" >&2
    exit 2
fi

dbus_call() {
    if command -v qdbus >/dev/null 2>&1; then
        qdbus org.kde.plasmashell /PlasmaShell \
              org.kde.PlasmaShell.evaluateScript "$1"
    elif command -v qdbus6 >/dev/null 2>&1; then
        qdbus6 org.kde.plasmashell /PlasmaShell \
               org.kde.PlasmaShell.evaluateScript "$1"
    elif [ -x /usr/lib/qt6/bin/qdbus ]; then
        /usr/lib/qt6/bin/qdbus org.kde.plasmashell /PlasmaShell \
              org.kde.PlasmaShell.evaluateScript "$1"
    else
        dbus-send --session --print-reply --dest=org.kde.plasmashell \
            /PlasmaShell org.kde.PlasmaShell.evaluateScript "string:$1"
    fi
}

start=$(( $(date +%s) - 2 ))   # small margin for clock skew

if ! dbus_call "$(cat "$js_file")"; then
    echo "[s4.1-eval] evaluateScript FAILED — is plasmashell running and is" >&2
    echo "[s4.1-eval] the scripting interface enabled (KAuthorized)?" >&2
    exit 1
fi

echo
echo "--- [AERODOCK-S4.1] lines from the plasmashell journal (this call) ---"
journalctl --user --since "@$start" --no-pager 2>/dev/null \
    | grep -F "[AERODOCK-S4.1]" | tail -60 \
    || echo "(no [AERODOCK-S4.1] lines found — check: journalctl --user -b | grep AERODOCK-S4.1)"
