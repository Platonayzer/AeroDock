#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-2.0-or-later
#
# AeroDock S3.1 — seed the pinned-launcher list of the AeroDock panel
# containment for the runtime persistence scenarios, via kwriteconfig6.
# Writes ONLY the containment's own [Containments][N][Pinned] group.
#
# Safe by construction: runs the S1 config backup FIRST (S2-06 kit
# convention); writes only after verifying the target containment's
# plugin is org.aerodock.panel via kreadconfig6 (REFUSED otherwise);
# refuses multiple/absent AeroDock containments and non-"applications:"
# values; never touches any other group, file or containment.
#
# Usage (from the repository root):
#   bash tests/s3.1/s3.1-seed-pinned.sh "applications:org.kde.dolphin.desktop"
#   bash tests/s3.1/s3.1-seed-pinned.sh "applications:org.kde.dolphin.desktop,applications:org.kde.konsole.desktop"
#   bash tests/s3.1/s3.1-seed-pinned.sh --clear      # removes the key again
#
# Run this while plasmashell is STOPPED (see tests/s3.1/README.md): a
# running plasmashell holds the config file in memory and its next flush
# would overwrite an external write made while it runs.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
appletsrc="$CONFIG_DIR/plasma-org.kde.plasma.desktop-appletsrc"

if [ "$#" -ne 1 ]; then
    echo "usage: $0 \"applications:<menu-id>[,applications:<menu-id>...]\" | --clear"
    exit 1
fi

value="$1"

# Validate the value before touching anything: every entry must be an
# applications: launcher URL (the form TasksModel persists; the model
# itself rejects duplicates and invalid URLs on load —
# launchertasksmodel.cpp:412-415, 445-454).
if [ "$value" = "--clear" ]; then
    clear_mode=1
else
    clear_mode=0
    IFS=',' read -ra entries <<< "$value"
    for entry in "${entries[@]}"; do
        case "$entry" in
            applications:*) ;;
            *) echo "[AERODOCK-S3.1] REFUSED: entry '$entry' is not an applications: URL"
               exit 1 ;;
        esac
    done
fi

if [ ! -f "$appletsrc" ]; then
    echo "[AERODOCK-S3.1] appletsrc not found: $appletsrc"
    exit 1
fi

# Containment ids whose plugin is org.aerodock.panel (top-level
# [Containments][N] groups only).
aerodock_ids="$(awk -F= '
    /^\[Containments\]\[[0-9]+\]$/ { group = $0 }
    /^plugin\=/ && $2 == "org.aerodock.panel" {
        gsub(/^\[Containments\]\[|\]$/, "", group)
        print group
    }' "$appletsrc")"

if [ -z "$aerodock_ids" ]; then
    echo "[AERODOCK-S3.1] REFUSED: no org.aerodock.panel containment found — create the dock first (tests/s2/s2-create-dock.sh)"
    exit 1
fi

id_count="$(printf '%s\n' "$aerodock_ids" | wc -l)"
if [ "$id_count" -gt 1 ]; then
    echo "[AERODOCK-S3.1] REFUSED: multiple AeroDock containments ($aerodock_ids) — keep exactly one for the test"
    exit 1
fi

N="$aerodock_ids"

plugin="$(kreadconfig6 --file "$appletsrc" --group Containments --group "$N" --key plugin || true)"
if [ "$plugin" != "org.aerodock.panel" ]; then
    echo "[AERODOCK-S3.1] REFUSED: containment $N plugin is '${plugin:-<empty>}', not org.aerodock.panel"
    exit 1
fi

if pgrep -x plasmashell >/dev/null 2>&1; then
    echo "[AERODOCK-S3.1] WARNING: plasmashell is running — its in-memory config"
    echo "[AERODOCK-S3.1] flush can overwrite this external write. The README procedure"
    echo "[AERODOCK-S3.1] seeds while stopped:"
    echo "[AERODOCK-S3.1]   systemctl --user stop plasma-plasmashell.service"
fi

# S2-06 kit convention: back up the Plasma configuration before writing.
bash "$SCRIPT_DIR/../s1/s1-backup-config.sh"

if [ "$clear_mode" -eq 1 ]; then
    kwriteconfig6 --file "$appletsrc" --delete \
        --group Containments --group "$N" --group Pinned \
        --key pinnedLaunchers
    echo "[AERODOCK-S3.1] cleared [Containments][$N][Pinned] pinnedLaunchers (key deleted)"
else
    kwriteconfig6 --file "$appletsrc" \
        --group Containments --group "$N" --group Pinned \
        --key pinnedLaunchers "$value"
    echo "[AERODOCK-S3.1] seeded [Containments][$N][Pinned] pinnedLaunchers = $value"
fi

bash "$SCRIPT_DIR/s3.1-verify-pinned.sh"
