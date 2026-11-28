#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AeroDock S1 helper — run a Plasma scripting-API JavaScript file
# through the plasmashell DBus scripting interface:
#
#   service: org.kde.plasmashell
#   path:    /PlasmaShell
#   method:  org.kde.PlasmaShell.evaluateScript(QString)
#
# print() output goes to the plasmashell journal; this helper shows the
# [AERODOCK-S1]-tagged lines produced since the call started.
#
# Usage: s1-eval.sh <script.js>

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

js_file="${1:-}"
if [ -z "$js_file" ] || [ ! -f "$js_file" ]; then
    echo "usage: $0 <script.js>" >&2
    exit 2
fi

# Call the evaluateScript method with whichever DBus client exists.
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
    echo "[s1-eval] evaluateScript FAILED." >&2
    echo "[s1-eval] Checks: is a Plasma session running (pgrep plasmashell)?" >&2
    echo "[s1-eval] Is shell scripting authorized on this system" >&2
    echo "[s1-eval] (KAuthorized: plasma-desktop/scripting_console)?" >&2
    echo "[s1-eval] Alternative: paste the JS file into plasma-interactiveconsole." >&2
    exit 1
fi

# print() output lands in the plasmashell journal — collect fresh lines.
sleep 1
if journalctl --user --no-pager --since "@$start" 2>/dev/null \
        | grep -F "[AERODOCK-S1]"; then
    exit 0
fi

echo "[s1-eval] No [AERODOCK-S1] lines in the journal since the call."
echo "[s1-eval] Fallback 1: journalctl --user -n 300 --no-pager | grep -F '[AERODOCK-S1]'"
echo "[s1-eval] Fallback 2: run the same file in plasma-interactiveconsole"
echo "[s1-eval]             (GUI) and read its output pane."
exit 0
