#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AeroDock S1 step 1 — collect the exact target-environment facts the
# runtime validation depends on (task §3): distro, Plasma / KWin / Qt
# versions, session type, tool availability (kpackagetool6 options,
# plasma-interactiveconsole, DBus scripting interface, systemd unit).
# Read-only: changes nothing on the system.
#
# Output: tests/s1/results/s1-env.txt

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RESULTS_DIR="${S1_RESULTS_DIR:-$SCRIPT_DIR/results}"
mkdir -p "$RESULTS_DIR"
out="$RESULTS_DIR/s1-env.txt"

section() { echo; echo "=== $1 ==="; }
try() {   # label, then command; never aborts the capture
    echo "--- $1"
    shift
    if command -v "$1" >/dev/null 2>&1; then
        "$@" 2>&1 || echo "(command failed: $*)"
    else
        echo "(not installed: $1)"
    fi
}

dbus_probe() {
    # Probe the plasmashell scripting interface with a no-op script.
    if command -v qdbus >/dev/null 2>&1; then
        qdbus org.kde.plasmashell /PlasmaShell \
              org.kde.PlasmaShell.evaluateScript "var a = 1;" \
            && echo "DBus scripting interface: OK (qdbus)"
    elif command -v qdbus6 >/dev/null 2>&1; then
        qdbus6 org.kde.plasmashell /PlasmaShell \
               org.kde.PlasmaShell.evaluateScript "var a = 1;" \
            && echo "DBus scripting interface: OK (qdbus6)"
    elif [ -x /usr/lib/qt6/bin/qdbus ]; then
        /usr/lib/qt6/bin/qdbus org.kde.plasmashell /PlasmaShell \
              org.kde.PlasmaShell.evaluateScript "var a = 1;" \
            && echo "DBus scripting interface: OK (/usr/lib/qt6/bin/qdbus)"
    else
        dbus-send --session --print-reply --dest=org.kde.plasmashell \
            /PlasmaShell org.kde.PlasmaShell.evaluateScript "string:var a = 1;" \
            && echo "DBus scripting interface: OK (dbus-send)"
    fi
}

{
    echo "AeroDock S1 — target environment capture"
    echo "date: $(date -Is)"
    echo "kit:  $SCRIPT_DIR"

    section "Distribution"
    try "cat /etc/os-release" cat /etc/os-release
    try "uname -a" uname -a

    section "Session"
    echo "XDG_SESSION_TYPE=${XDG_SESSION_TYPE:-<unset>}"
    echo "XDG_CURRENT_DESKTOP=${XDG_CURRENT_DESKTOP:-<unset>}"
    echo "WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-<unset>}"
    try "pgrep -a plasmashell" pgrep -a plasmashell

    section "Plasma / KWin / Qt versions"
    try "plasmashell --version" plasmashell --version
    try "kwin_wayland --version" kwin_wayland --version
    try "qmake6 -query QT_VERSION" qmake6 -query QT_VERSION
    try "pacman -Q plasma-workspace plasma-desktop libplasma kwin layer-shell-qt kpackage qt6-base plasma-sdk" \
        pacman -Q plasma-workspace plasma-desktop libplasma kwin layer-shell-qt kpackage qt6-base plasma-sdk

    section "kpackagetool6 (version and available options)"
    try "kpackagetool6 --version" kpackagetool6 --version
    try "kpackagetool6 --help" kpackagetool6 --help

    section "Tool availability"
    for tool in plasma-interactiveconsole plasmoidviewer kreadconfig6 \
                qdbus qdbus6 dbus-send jq journalctl systemctl git; do
        if command -v "$tool" >/dev/null 2>&1; then
            echo "$tool: $(command -v "$tool")"
        else
            echo "$tool: NOT FOUND"
        fi
    done

    section "Plasma Shell systemd user unit"
    try "systemctl --user status plasma-plasmashell.service (head)" \
        bash -c 'systemctl --user status plasma-plasmashell.service --no-pager 2>&1 | head -n 5'
    try "systemctl --user list-units plasma-plasmashell.service" \
        systemctl --user list-units plasma-plasmashell.service --no-legend

    section "Plasma DBus scripting interface probe (evaluateScript)"
    dbus_probe 2>&1 || echo "DBus scripting interface: NOT AVAILABLE (see error above)"

    section "Installed AeroDock package paths"
    for d in "$HOME/.local/share/plasma/plasmoids/org.aerodock.panel" \
             "/usr/share/plasma/plasmoids/org.aerodock.panel"; do
        if [ -d "$d" ]; then
            echo "FOUND: $d"
        else
            echo "absent: $d"
        fi
    done
} | tee "$out"

echo
echo "[s1-env] Saved: $out"
