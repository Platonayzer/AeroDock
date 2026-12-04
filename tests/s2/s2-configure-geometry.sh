#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AeroDock S2.1 — apply the dock geometry configuration to the EXISTING
# AeroDock panel (task §4). Backs up both Plasma config files first
# (reusing the S1 backup script, which never overwrites an existing
# backup), then runs js/s2-configure-geometry.js.
# Kit version: S2-KIT-V3 (2026-12-02).
#
# The script configures ONLY the org.aerodock.panel instance (selected
# by type). It refuses when several AeroDock instances exist; other
# panels are never touched.
#
# Output: tests/s2/results/s2-configure.txt

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RESULTS_DIR="${S2_RESULTS_DIR:-$SCRIPT_DIR/results}"
mkdir -p "$RESULTS_DIR"

# --- step 0: config backup (same protection as every S1 test) ---------
S1_BACKUP="$SCRIPT_DIR/../s1/s1-backup-config.sh"
if [ -x "$S1_BACKUP" ] || [ -f "$S1_BACKUP" ]; then
    bash "$S1_BACKUP"
else
    echo "[s2-configure] WARNING: S1 backup script not found at $S1_BACKUP" >&2
    echo "[s2-configure] continuing WITHOUT a config backup" >&2
fi

echo
echo "Applying the S2 dock geometry (bottom / center / fit / floating / none)..."
bash "$SCRIPT_DIR/s2-eval.sh" "$SCRIPT_DIR/js/s2-configure-geometry.js" \
    | tee "$RESULTS_DIR/s2-configure.txt"

echo
echo "[s2-configure] Verify the result:"
echo "  bash $SCRIPT_DIR/s2-verify-config.sh"
echo "[s2-configure] A panel restart is NOT required; changes apply immediately."
