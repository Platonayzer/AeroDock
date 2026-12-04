#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AeroDock S1 evidence — collect plasmashell journal logs for the
# current boot and flag anything relevant to org.aerodock.panel:
# plugin-loading and QML errors (task §5/§12 "Runtime logs").
# Read-only: changes nothing.
#
# Output: tests/s1/results/s1-journal.txt

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RESULTS_DIR="${S1_RESULTS_DIR:-$SCRIPT_DIR/results}"
mkdir -p "$RESULTS_DIR"
out="$RESULTS_DIR/s1-journal.txt"

if ! journalctl --user -b --no-pager >"$out" 2>/dev/null; then
    journalctl --user -n 2000 --no-pager >"$out" 2>/dev/null \
        || { echo "[s1-logs] journalctl --user failed — no journal access?" >&2; exit 1; }
fi

echo "Full user journal for this boot saved: $out ($(wc -l <"$out") lines)"
echo
echo "== Lines mentioning aerodock / org.aerodock.panel =="
if grep -in "aerodock" "$out"; then
    :
else
    echo "(none — no aerodock mentions in the journal at all)"
fi

echo
echo "== [AERODOCK-S1] script output lines (from the kit itself) =="
grep -F "[AERODOCK-S1]" "$out" | tail -40 || echo "(none yet — run the other kit scripts first)"

echo
echo "== Potentially relevant errors (QML / plugin loading / containment) =="
if grep -iE "qml|plasmoid|containment|plugin" "$out" \
        | grep -iE "error|fail|warn" | tail -60; then
    :
else
    echo "(none — no QML/plugin/containment errors or warnings found)"
fi

echo
echo "[s1-logs] Review the files above; for live follow-up use:"
echo "[s1-logs]   journalctl --user -f | grep -iE 'aerodock|plasmashell'"
