#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AeroDock S1.1 — verify the INSTALLED org.aerodock.panel package
# (task §5):
#   * package ID and version in the kpackagetool6 listing,
#   * installation path (user scope first, system scope fallback),
#   * metadata (jq) — Id, Version, X-Plasma-ContainmentType,
#   * QML root type of the installed main.qml (ContainmentItem),
#   * absence of the forbidden "CustomPanel" literal,
#   * parity between the installed package and the repository copy.
# Read-only: changes nothing.
#
# Output: tests/s1/results/s1-package.txt (+ s1-package-repo-vs-installed.diff)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
RESULTS_DIR="${S1_RESULTS_DIR:-$SCRIPT_DIR/results}"
mkdir -p "$RESULTS_DIR"
out="$RESULTS_DIR/s1-package.txt"
diff_out="$RESULTS_DIR/s1-package-repo-vs-installed.diff"

PKG_ID="org.aerodock.panel"

# Locate the installed package (user scope first).
PKG_DIR=""
for d in "$HOME/.local/share/plasma/plasmoids/$PKG_ID" \
         "/usr/share/plasma/plasmoids/$PKG_ID"; do
    if [ -d "$d" ]; then
        PKG_DIR="$d"
        break
    fi
done

{
    echo "AeroDock S1.1 — installed package verification"
    echo "date: $(date -Is)"
    echo

    echo "=== kpackagetool6 listing (type Plasma/Applet, aerodock lines) ==="
    if kpackagetool6 -t Plasma/Applet -l 2>&1 | grep -i "aerodock"; then
        echo "(found in listing)"
    else
        echo "!! org.aerodock.panel NOT found in kpackagetool6 -l output"
    fi
    echo
    echo "=== installation path ==="
    if [ -n "$PKG_DIR" ]; then
        echo "FOUND: $PKG_DIR"
    else
        echo "!! package directory not found (neither user nor system scope)"
    fi
} | tee "$out"

if [ -z "$PKG_DIR" ]; then
    echo
    echo "[s1-package] ABORT: package not installed — run the S0 install first" >&2
    exit 1
fi

{
    echo
    echo "=== installed metadata.json (jq) ==="
    jq . "$PKG_DIR/metadata.json"
    echo
    echo "=== key metadata fields ==="
    echo "KPlugin.Id                 = $(jq -r '.KPlugin.Id' "$PKG_DIR/metadata.json")"
    echo "KPlugin.Version            = $(jq -r '.KPlugin.Version' "$PKG_DIR/metadata.json")"
    echo "KPlugin.Name               = $(jq -r '.KPlugin.Name' "$PKG_DIR/metadata.json")"
    echo "X-Plasma-ContainmentType   = $(jq -r '."X-Plasma-ContainmentType"' "$PKG_DIR/metadata.json")"
    echo "X-Plasma-API-Minimum-Version = $(jq -r '."X-Plasma-API-Minimum-Version"' "$PKG_DIR/metadata.json")"
    echo
    echo "=== installed files ==="
    (cd "$PKG_DIR" && find . -type f | sort)
    echo
    echo "=== QML root of the installed main.qml ==="
    grep -n "ContainmentItem" "$PKG_DIR/contents/ui/main.qml" || true
    grep -n "PlasmoidItem" "$PKG_DIR/contents/ui/main.qml" || echo "(no PlasmoidItem — correct)"
    echo
    echo "=== forbidden 'CustomPanel' literal in the installed package ==="
    if grep -rn "CustomPanel" "$PKG_DIR"; then
        echo "!! CustomPanel FOUND — must not be used"
    else
        echo "none (correct)"
    fi
} | tee -a "$out"

echo
echo "=== repo copy vs installed package ===" | tee -a "$out"
if diff -r "$REPO_ROOT/panel/$PKG_ID" "$PKG_DIR" >"$diff_out" 2>&1; then
    echo "IDENTICAL to the repository copy ($REPO_ROOT/panel/$PKG_ID)." | tee -a "$out"
else
    echo "DIFFERS from the repository copy — see $diff_out" | tee -a "$out"
    cat "$diff_out" | tee -a "$out"
fi

echo | tee -a "$out"
echo "[s1-package] Saved: $out (and $diff_out)"
