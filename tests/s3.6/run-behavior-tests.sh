#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AeroDock S3.6 — behavioral test runner: executes the S3.6 dispatcher
# tests (tasktools-tests.mjs) against the REAL
# panel/org.aerodock.panel/contents/code/TaskTools.js with a mock
# TasksModel — no Plasma, no Qt, no X, no installation; nothing is
# modified.
#
# Requirements: Node.js >= 18 (node --test). Exit code 0 = all green.
#
# Usage: bash tests/s3.6/run-behavior-tests.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if ! command -v node >/dev/null 2>&1; then
    echo "[AERODOCK-S3.6] node not found — install Node.js >= 18 to run" \
         "the S3.6 behavioral tests" >&2
    exit 127
fi

echo "[AERODOCK-S3.6] node $(node --version)"
exec node --test "$SCRIPT_DIR/tasktools-tests.mjs"
