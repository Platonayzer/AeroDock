#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-2.0-or-later
#
# AeroDock S3.1 — read the persisted pinned-launcher list of the
# AeroDock panel containment from plasma-org.kde.plasma.desktop-appletsrc
# ([Containments][N][Pinned] pinnedLaunchers), via kreadconfig6 with
# nested --group arguments (verified kreadconfig6 syntax).
#
# READ-ONLY: changes nothing.
# Output: stdout (tagged [AERODOCK-S3.1]).
# Exit codes: 0 = list read; 1 = no/ambiguous AeroDock containment.
#
# Usage: bash tests/s3.1/s3.1-verify-pinned.sh

set -euo pipefail

CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
appletsrc="$CONFIG_DIR/plasma-org.kde.plasma.desktop-appletsrc"

if [ ! -f "$appletsrc" ]; then
    echo "[AERODOCK-S3.1] appletsrc not found: $appletsrc"
    exit 1
fi

# Containment ids whose plugin is org.aerodock.panel. The section pattern
# is anchored to TOP-LEVEL [Containments][N] groups only (unlike the S2
# kit's pattern) so a nested [Containments][N][Applets][M] section can
# never shadow the plugin= lookup.
aerodock_ids="$(awk -F= '
    /^\[Containments\]\[[0-9]+\]$/ { group = $0 }
    /^plugin\=/ && $2 == "org.aerodock.panel" {
        gsub(/^\[Containments\]\[|\]$/, "", group)
        print group
    }' "$appletsrc")"

if [ -z "$aerodock_ids" ]; then
    echo "[AERODOCK-S3.1] no org.aerodock.panel containment found — create the dock first (tests/s2/s2-create-dock.sh)"
    exit 1
fi

id_count="$(printf '%s\n' "$aerodock_ids" | wc -l)"
if [ "$id_count" -gt 1 ]; then
    echo "[AERODOCK-S3.1] REFUSED: multiple AeroDock containments found ($aerodock_ids) — keep exactly one for the test"
    exit 1
fi

N="$aerodock_ids"
echo "[AERODOCK-S3.1] date: $(date -Is)"
echo "[AERODOCK-S3.1] containment id: $N"
echo "[AERODOCK-S3.1] plugin: $(kreadconfig6 --file "$appletsrc" \
    --group Containments --group "$N" --key plugin)"

val="$(kreadconfig6 --file "$appletsrc" \
          --group Containments --group "$N" --group Pinned \
          --key pinnedLaunchers 2>/dev/null || true)"

if [ -n "$val" ]; then
    echo "[AERODOCK-S3.1] [Containments][$N][Pinned] pinnedLaunchers = $val"
    echo "[AERODOCK-S3.1] entries: $(printf '%s' "$val" | tr ',' '\n' | grep -c . || true)"
else
    echo "[AERODOCK-S3.1] [Containments][$N][Pinned] pinnedLaunchers = (absent — nothing persisted yet)"
    echo "[AERODOCK-S3.1] entries: 0"
fi

# Raw-group alternative (independent of kreadconfig6):
#   sed -n "/^\[Containments\]\[$N\]\[Pinned\]/,/^\[/p" "$appletsrc"
