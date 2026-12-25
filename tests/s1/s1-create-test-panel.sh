#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AeroDock S1.2 — verify the script-based creation mechanism
# (task §6): new Panel("org.aerodock.panel") through the Plasma
# scripting API — the same creation path the "Add Panel" menu uses.
#
# The script first shows the current panels (so a duplicate is never
# created blindly), then creates ONE test instance and prints its
# containment id. RECORD that id: s1-remove-test-panel.sh <id> removes
# exactly this instance afterwards.
#
# Output: tests/s1/results/s1-create-before.txt / s1-create-after.txt

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RESULTS_DIR="${S1_RESULTS_DIR:-$SCRIPT_DIR/results}"
mkdir -p "$RESULTS_DIR"

echo "Panels BEFORE creation (existing AeroDock instances are listed):"
if ! bash "$SCRIPT_DIR/s1-eval.sh" "$SCRIPT_DIR/js/s1-inspect-panels.js" \
        | tee "$RESULTS_DIR/s1-create-before.txt"; then
    echo "(enumeration FAILED — see the s1-eval messages above.)"
    echo "If the DBus scripting interface is unavailable, paste"
    echo "tests/s1/js/s1-create-test-panel.js into plasma-interactiveconsole instead."
fi

echo
echo "Creating one test instance: new Panel(\"org.aerodock.panel\") ..."
if ! bash "$SCRIPT_DIR/s1-eval.sh" "$SCRIPT_DIR/js/s1-create-test-panel.js" \
        | tee "$RESULTS_DIR/s1-create-after.txt"; then
    echo "evaluateScript FAILED — the test panel was probably NOT created (DBus error)."
fi

echo
echo ">>> A new panel should now be visible at a free screen edge."
echo ">>> RECORD the 'CREATED test panel id=NN' line above."
echo ">>> Remove the test instance afterwards with:"
echo ">>>     tests/s1/s1-remove-test-panel.sh NN"
