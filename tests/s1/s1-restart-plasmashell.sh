#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AeroDock S1.4 — verify the panel survives a Plasma Shell restart
# (task §8). Interactive: asks for explicit confirmation before
# restarting anything (panels blink; open applications are NOT
# affected).
#
# Mechanism check first: uses the systemd user unit if it exists,
# otherwise falls back to `plasmashell --replace`.
# After the restart the script re-enumerates the panels and compares
# the id sets (same ids = restored exactly, no duplicates, nothing lost).
#
# Output: tests/s1/results/s1-restart-before.txt / s1-restart-after.txt

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RESULTS_DIR="${S1_RESULTS_DIR:-$SCRIPT_DIR/results}"
mkdir -p "$RESULTS_DIR"

unit="plasma-plasmashell.service"

echo "Panels BEFORE restart:"
bash "$SCRIPT_DIR/s1-eval.sh" "$SCRIPT_DIR/js/s1-inspect-panels.js" \
    | tee "$RESULTS_DIR/s1-restart-before.txt"

echo
echo "Restart mechanism check:"
if systemctl --user list-units "$unit" --all --no-legend 2>/dev/null | grep -q .; then
    via_unit="yes"
    echo "  systemd user unit found: $unit"
else
    via_unit="no"
    echo "  systemd user unit NOT found: $unit"
    echo "  fallback will be used: plasmashell --replace"
fi

echo
echo "WARNING: Plasma Shell is about to restart."
echo "  - all panels will blink and desktop widgets will reload"
echo "  - open applications are NOT affected"
echo "  - nothing is deleted; configuration stays on disk"
read -r -p "Proceed with the restart? [y/N] " answer
case "$answer" in
    y|Y|yes|Yes|YES) ;;
    *) echo "Aborted — nothing was touched."; exit 0 ;;
esac

echo "Restarting Plasma Shell ..."
if [ "$via_unit" = "yes" ]; then
    systemctl --user restart "$unit"
else
    setsid plasmashell --replace >/dev/null 2>&1 &
fi

echo "Waiting for the shell to come back (${S1_RESTART_WAIT:-12}s) ..."
sleep "${S1_RESTART_WAIT:-12}"

echo
echo "Panels AFTER restart:"
if ! bash "$SCRIPT_DIR/s1-eval.sh" "$SCRIPT_DIR/js/s1-inspect-panels.js" \
        | tee "$RESULTS_DIR/s1-restart-after.txt"; then
    echo "(post-restart enumeration FAILED — the shell may still be starting;"
    echo " re-run: tests/s1/s1-list-panels.sh)"
fi

# Compare the panel id sets (before vs after).
before_ids="$(grep -o 'panel id=[0-9]\+' "$RESULTS_DIR/s1-restart-before.txt" \
              | cut -d= -f2 | sort -n | tr '\n' ' ' || true)"
after_ids="$(grep -o 'panel id=[0-9]\+' "$RESULTS_DIR/s1-restart-after.txt" \
             | cut -d= -f2 | sort -n | tr '\n' ' ' || true)"

echo
echo "Panel ids before: ${before_ids:-<none captured>}"
echo "Panel ids after:  ${after_ids:-<none captured>}"

if [ -n "$before_ids" ] && [ "$before_ids" = "$after_ids" ]; then
    echo "RESULT: identical panel id sets — layout restored exactly"
    echo "        (AeroDock containment preserved, no duplicates, none lost)."
elif [ -z "$after_ids" ]; then
    echo "RESULT: no panels captured after the restart — the shell may still"
    echo "        be starting. Re-run: tests/s1/s1-list-panels.sh"
else
    echo "RESULT: panel id sets differ — compare:"
    echo "  $RESULTS_DIR/s1-restart-before.txt"
    echo "  $RESULTS_DIR/s1-restart-after.txt"
fi
