#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AeroDock S4.1 — runner for js/s4.1-create-multi-screen.js: one
# AeroDock panel per screen (the S4.0 research § 4.9 option-1
# approach). Backs up both Plasma config files first (reusing the S1
# backup script, which never overwrites an existing backup), then
# creates/re-asserts one org.aerodock.panel instance per reported
# screen. Idempotent and guarded: nothing is removed, no screen ever
# gets a second instance.
#
# Output: tests/s4.1/results/s4.1-multi-screen.txt

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RESULTS_DIR="${S41_RESULTS_DIR:-$SCRIPT_DIR/results}"
mkdir -p "$RESULTS_DIR"

# --- step 0: config backup (same protection as every S1/S2 test) --------
S1_BACKUP="$SCRIPT_DIR/../s1/s1-backup-config.sh"
if [ -x "$S1_BACKUP" ] || [ -f "$S1_BACKUP" ]; then
    bash "$S1_BACKUP"
else
    echo "[s4.1-multi] WARNING: S1 backup script not found at $S1_BACKUP" >&2
    echo "[s4.1-multi] continuing WITHOUT a config backup" >&2
fi

echo
echo "Creating one AeroDock dock per screen (S4.1 multi-monitor)..."
bash "$SCRIPT_DIR/s4.1-eval.sh" "$SCRIPT_DIR/js/s4.1-create-multi-screen.js" \
    | tee "$RESULTS_DIR/s4.1-multi-screen.txt"

echo
echo "[s4.1-multi] Each screen should now host exactly one floating AeroDock."
echo "[s4.1-multi] Each instance keeps its OWN pin list (one KConfig [Pinned]"
echo "[s4.1-multi] group per containment id). Seed each instance separately:"
echo "[s4.1-multi]   bash $SCRIPT_DIR/../s3.1/s3.1-seed-pinned.sh"
echo "[s4.1-multi] Record the result in tests/s4.1/results/ (row W9) —"
echo "[s4.1-multi] until then the row stays NOT TESTED."
