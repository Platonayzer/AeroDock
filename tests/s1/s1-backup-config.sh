#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AeroDock S1 step 0 — protect the current Plasma configuration BEFORE
# any panel testing (task §4). Creates timestamped backups of:
#
#   ~/.config/plasmashellrc
#   ~/.config/plasma-org.kde.plasma.desktop-appletsrc
#
# Safe by construction: never overwrites an existing backup (a new
# timestamp/suffix is used instead), never deletes or resets anything.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RESULTS_DIR="${S1_RESULTS_DIR:-$SCRIPT_DIR/results}"
mkdir -p "$RESULTS_DIR"

CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
stamp="$(date +%Y%m%d-%H%M%S)"

for name in plasmashellrc plasma-org.kde.plasma.desktop-appletsrc; do
    src="$CONFIG_DIR/$name"
    if [ ! -f "$src" ]; then
        echo "[s1-backup] SKIP (not present): $src"
        continue
    fi
    dst="$src.aerodock-s1.$stamp.bak"
    if [ -e "$dst" ]; then
        # Never overwrite an existing backup: find a free suffix.
        n=1
        while [ -e "$src.aerodock-s1.$stamp.$n.bak" ]; do
            n=$((n + 1))
        done
        dst="$src.aerodock-s1.$stamp.$n.bak"
    fi
    cp -a "$src" "$dst"
    echo "[s1-backup] backed up: $src -> $dst"
    sha256sum "$dst"
done

echo
echo "[s1-backup] All AeroDock S1 backups currently on disk:"
ls -1 "$CONFIG_DIR"/*.aerodock-s1.*.bak 2>/dev/null || echo "(none)"

echo
echo "[s1-backup] Restore procedure (only if ever needed):"
echo "  1) log out of the Plasma session"
echo "  2) from a console/TTY copy the backup over the original, e.g.:"
echo "       cp -a '$CONFIG_DIR/plasmashellrc.aerodock-s1.<stamp>.bak' '$CONFIG_DIR/plasmashellrc'"
echo "       cp -a '$CONFIG_DIR/plasma-org.kde.plasma.desktop-appletsrc.aerodock-s1.<stamp>.bak' '$CONFIG_DIR/plasma-org.kde.plasma.desktop-appletsrc'"
echo "  3) log back in"
