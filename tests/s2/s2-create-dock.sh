#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AeroDock S2.1 — create a NEW AeroDock dock with the S2 geometry
# defaults (task §4, "defaults for future installations").
#
# Only for machines WITHOUT an existing AeroDock panel: the JS refuses
# to run when one is already present, so re-running this can never
# produce duplicate docks. Requires the package to be installed
# (tests/s1/s1-verify-package.sh or kpackagetool6 -t Plasma/Applet -l).
#
# Output: tests/s2/results/s2-create.txt

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RESULTS_DIR="${S2_RESULTS_DIR:-$SCRIPT_DIR/results}"
mkdir -p "$RESULTS_DIR"

# --- step 0: config backup (same protection as every S1 test) ---------
S1_BACKUP="$SCRIPT_DIR/../s1/s1-backup-config.sh"
if [ -x "$S1_BACKUP" ] || [ -f "$S1_BACKUP" ]; then
    bash "$S1_BACKUP"
else
    echo "[s2-create] WARNING: S1 backup script not found at $S1_BACKUP" >&2
fi

echo
echo "Creating a new AeroDock dock preconfigured with the S2 geometry..."
bash "$SCRIPT_DIR/s2-eval.sh" "$SCRIPT_DIR/js/s2-create-dock.js" \
    | tee "$RESULTS_DIR/s2-create.txt"

echo
echo "[s2-create] A compact centered floating dock should now be visible"
echo "[s2-create] at the bottom of the screen."
echo "[s2-create] Verify: bash $SCRIPT_DIR/s2-verify-config.sh"
