#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AeroDock S4.1 — multi-screen helper: READ-ONLY inspection of the
# per-screen AeroDock panel instances and their independent pin lists
# (brief § 8: every screen gets its own instance, its own TasksModel
# and its own persisted pin list — nothing is shared).
#
# It enumerates every org.aerodock.panel containment recorded in the
# Plasma applets config, reports its screen assignment and its own
# [Pinned] group with the pin count, and flags an instance with no
# private pin group (an empty list is normal for a fresh instance; a
# MISSING group would be a sharing anomaly).
#
# Read-only: nothing is written, no service is touched, no backup is
# needed, no restart is performed.
#
# Usage: bash tests/s4.1/s4.1-multiscreen.sh

set -euo pipefail

CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}/plasma-org.kde.plasma.desktop-appletsrc"

echo "[AERODOCK-S4.1] multi-screen inspection (read-only)"
if [ ! -f "$CONFIG" ]; then
    echo "[AERODOCK-S4.1] no Plasma applets config found at: $CONFIG"
    echo "[AERODOCK-S4.1] (no Plasma session state here — run on the target)"
    exit 0
fi

echo "[AERODOCK-S4.1] scanning: $CONFIG"
echo

REPORT="$(awk '
    function flush() {
        if (is_aerodock && id != "") {
            printf "[AERODOCK-S4.1] AeroDock containment id=%s screen=%s\n", id, screen
            if (pinned_seen) {
                printf "[AERODOCK-S4.1]   own [Pinned] group: yes (%d pinned launcher(s))\n", pinned_count
            } else {
                printf "[AERODOCK-S4.1]   own [Pinned] group: NOT FOUND (fresh instance or anomaly)\n"
            }
            if (screen == "") {
                printf "[AERODOCK-S4.1]   note: no lastScreen key recorded yet\n"
            }
            count++
        }
        is_aerodock = 0; id = ""; screen = ""; pinned_seen = 0; pinned_count = 0
    }
    /^\[Containments\]\[[0-9]+\]$/ {
        flush()
        id = $0
        gsub(/^\[Containments\]\[|\]$/, "", id)
    }
    /^\[Containments\]\[[0-9]+\]\[Pinned\]$/ {
        pinned_seen = 1
    }
    /^plugin=/ {
        if ($0 ~ /org\.aerodock\.panel/) is_aerodock = 1
    }
    /^lastScreen=/ {
        screen = $0
        sub(/^lastScreen=/, "", screen)
    }
    /^pinnedLaunchers=/ {
        value = $0
        sub(/^pinnedLaunchers=/, "", value)
        if (value != "") pinned_count = split(value, parts, ",")
    }
    END { flush(); printf "COUNT=%d\n", count }
' "$CONFIG")"

echo "$REPORT" | grep -v "^COUNT=" || true
COUNT="$(echo "$REPORT" | grep -o "COUNT=[0-9]*" | cut -d= -f2)"

echo
if [ "${COUNT:-0}" -eq 0 ]; then
    echo "[AERODOCK-S4.1] no AeroDock containments recorded — add the panel(s) first."
else
    echo "[AERODOCK-S4.1] ${COUNT} AeroDock instance(s) found, each with its own"
    echo "[AERODOCK-S4.1] containment id and its own [Pinned] group expected."
fi
echo "[AERODOCK-S4.1] per-instance independence is the S3.1 architecture:"
echo "[AERODOCK-S4.1] one TasksModel per containment, pins persisted per"
echo "[AERODOCK-S4.1] containment (S4.1 § 8) — sharing here would be a defect."
echo "[AERODOCK-S4.1] inspection done."
