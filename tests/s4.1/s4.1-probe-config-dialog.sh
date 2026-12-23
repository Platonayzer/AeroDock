#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AeroDock S4.1 — RESEARCH PROBE R2 (S4.0 plan § S4.1 "Expected
# files": the config-dialog reachability question for S4.6):
#
#   Can a Panel CONTAINMENT open its own KConfig XT settings dialog?
#
# The experiment runs in a SCRATCH BUILD that never touches the
# product tree: this script copies panel/org.aerodock.panel into a
# temporary directory, renames the plugin to
# "org.aerodock.panel.probe", adds ONE dummy KConfig XT key
# (group [Probe], entry probeDummyKey, Bool) plus a minimal
# config.qml / configGeneral.qml pair, installs that copy as its own
# package, creates one probe panel through the scripting API and then
# tells the user exactly what to look for (the panel's edit-mode
# "Configure Panel..." wrench / the panel context menu) and how to
# record the result.
#
# Nothing of this enters the product package: the scratch lives in a
# temp dir, is installed under the probe id only, and
# --remove-teardown uninstalls it again. The product files
# (panel/org.aerodock.panel) are read-only for this script.
#
# Expected results to record (tests/s4.1/README.md, row W12):
#   REACHABLE   — the probe's own "General" page (with the dummy
#                 checkbox) appears in the panel config dialog;
#   NOT REACHABLE — only the stock panel pages appear (the answer is
#                 then: S4.6 needs the custom-dialog/internalAction
#                 fallback — research § 4.8 R2);
#   BROKEN — the dialog errors or the probe containment fails to load.
#
# Output: tests/s4.1/results/s4.1-config-dialog.txt (append your
# observations there — the row stays NOT TESTED until then).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
PRODUCT="$REPO_ROOT/panel/org.aerodock.panel"
PROBE_ID="org.aerodock.panel.probe"
RESULTS_DIR="${S41_RESULTS_DIR:-$SCRIPT_DIR/results}"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/aerodock-s41-probe.XXXXXX")"

mkdir -p "$RESULTS_DIR"

cleanup() {
    rm -rf "$WORK"
}
trap cleanup EXIT

# --- step 0: config backup (the kit convention) --------------------------
S1_BACKUP="$SCRIPT_DIR/../s1/s1-backup-config.sh"
if [ -x "$S1_BACKUP" ] || [ -f "$S1_BACKUP" ]; then
    bash "$S1_BACKUP"
else
    echo "[s4.1-probe] WARNING: S1 backup script not found at $S1_BACKUP" >&2
    echo "[s4.1-probe] continuing WITHOUT a config backup" >&2
fi

# --- step 1: teardown mode -------------------------------------------------
if [ "${1:-}" = "--remove-teardown" ]; then
    echo "[s4.1-probe] teardown: removing the probe panel and the scratch package ..."
    cat > "$WORK/s4.1-probe-remove.js" <<'JSEOF'
var existing = panels();
var removed = 0;
for (var i = 0; i < existing.length; ++i) {
    if (existing[i].type === "org.aerodock.panel.probe") {
        var pid = existing[i].id;
        print("[AERODOCK-S4.1] removing probe panel id=" + pid);
        panelById(pid).remove();
        ++removed;
    }
}
print("[AERODOCK-S4.1] probe panels removed: " + removed);
JSEOF
    bash "$SCRIPT_DIR/s4.1-eval.sh" "$WORK/s4.1-probe-remove.js" \
        | tee -a "$RESULTS_DIR/s4.1-config-dialog.txt" || true
    if kpackagetool6 --type Plasma/Applet --list 2>/dev/null | grep -q "$PROBE_ID"; then
        kpackagetool6 --type Plasma/Applet --remove "$PROBE_ID" \
            | tee -a "$RESULTS_DIR/s4.1-config-dialog.txt" || true
    fi
    command -v kbuildsycoca6 >/dev/null 2>&1 && kbuildsycoca6 --noincremental >/dev/null 2>&1 || true
    echo "[s4.1-probe] teardown complete (verify: kpackagetool6 -t Plasma/Applet -l | grep probe)."
    exit 0
fi

# --- step 2: refuse to run alongside a leftover probe --------------------
if kpackagetool6 --type Plasma/Applet --list 2>/dev/null | grep -q "$PROBE_ID"; then
    echo "[s4.1-probe] REFUSED: $PROBE_ID is already installed." >&2
    echo "[s4.1-probe] Remove it first:" >&2
    echo "[s4.1-probe]   $0 --remove-teardown" >&2
    exit 1
fi
if [ ! -d "$PRODUCT" ]; then
    echo "[s4.1-probe] REFUSED: product package not found at $PRODUCT" >&2
    exit 1
fi

# --- step 3: build the scratch copy ---------------------------------------
echo "[s4.1-probe] Building the scratch probe package in $WORK ..."
cp -a "$PRODUCT" "$WORK/$PROBE_ID"

# 3a. rename the plugin id and the visible name
sed -i 's|"Id": "org.aerodock.panel"|"Id": "'"$PROBE_ID"'"|; s|"Name": "AeroDock"|"Name": "AeroDock Config Probe"|' \
    "$WORK/$PROBE_ID/metadata.json"
grep -q "\"Id\": \"$PROBE_ID\"" "$WORK/$PROBE_ID/metadata.json" \
    || { echo "[s4.1-probe] REFUSED: metadata patch failed (Id literal not found)" >&2; exit 1; }

# 3b. add the dummy KConfig XT key (group [Probe], probeDummyKey: Bool)
python3 - "$WORK/$PROBE_ID/contents/config/main.xml" <<'PYEOF'
import sys
from pathlib import Path
p = Path(sys.argv[1])
src = p.read_text(encoding="utf-8")
probe_group = """  <group name="Probe">
    <entry name="probeDummyKey" type="Bool">
      <label>Dummy key for the S4.1 config-dialog reachability probe (research R2); never shipped in the product package.</label>
      <default>false</default>
    </entry>
  </group>

</kcfg>"""
if "probeDummyKey" in src:
    sys.exit("probe key already present — refusing to double-patch")
p.write_text(src.replace("</kcfg>", probe_group), encoding="utf-8")
PYEOF

# 3c. config.qml — the ConfigModel with one General page
cat > "$WORK/$PROBE_ID/contents/ui/config.qml" <<'QMLEOF'
/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later

    S4.1 config-dialog PROBE page registration (scratch build only —
    never part of the product package).
*/
import org.kde.plasma.plasmoid
import QtQuick

import org.kde.kirigami as Kirigami
import org.kde.plasma.configuration as PlasmaConfig

PlasmaConfig.ConfigModel {
    PlasmaConfig.ConfigCategory {
        name: i18n("General")
        icon: "preferences-system-windows"
        source: "configGeneral.qml"
    }
}
QMLEOF

# 3d. configGeneral.qml — the stub page with the dummy key
cat > "$WORK/$PROBE_ID/contents/ui/configGeneral.qml" <<'QMLEOF'
/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later

    S4.1 config-dialog PROBE page (scratch build only). One dummy
    checkbox bound to the dummy KConfig XT key probeDummyKey: if this
    page is reachable from the panel's config dialog, a Panel
    containment can own settings pages (the answer S4.6 needs).
*/
import QtQuick
import QtQuick.Controls as QQC2

import org.kde.kirigami as Kirigami

QQC2.CheckBox {
    text: i18n("Probe dummy key (cfg_probeDummyKey)")
    checked: cfg_probeDummyKey
    onToggled: cfg_probeDummyKey = checked
}
QMLEOF

# --- step 4: install the scratch package ---------------------------------
echo "[s4.1-probe] Installing the scratch package ($PROBE_ID) ..."
if ! kpackagetool6 --type Plasma/Applet --install "$WORK/$PROBE_ID" \
        | tee -a "$RESULTS_DIR/s4.1-config-dialog.txt"; then
    echo "[s4.1-probe] install FAILED — see above; nothing was created." >&2
    exit 1
fi
command -v kbuildsycoca6 >/dev/null 2>&1 && kbuildsycoca6 --noincremental >/dev/null 2>&1 || true

# --- step 5: create the probe panel (guarded, scripting API) --------------
cat > "$WORK/s4.1-probe-create.js" <<'JSEOF'
var existing = panels();
var probes = 0;
for (var i = 0; i < existing.length; ++i) {
    if (existing[i].type === "org.aerodock.panel.probe") {
        ++probes;
        print("[AERODOCK-S4.1] REFUSED: a probe panel already exists (id="
              + existing[i].id + ") — remove it first"
              + " (s4.1-probe-config-dialog.sh --remove-teardown).");
    }
}
if (probes === 0) {
    var made = new Panel("org.aerodock.panel.probe");
    made.location = "bottom";
    made.height = 48;
    print("[AERODOCK-S4.1] PROBE panel created id=" + made.id
          + " type=" + made.type + " location=" + made.location);
    print("[AERODOCK-S4.1] open edit mode on the probe panel and use its");
    print("[AERODOCK-S4.1] Configure Panel... control, or right-click it.");
}
JSEOF

echo "[s4.1-probe] Creating the probe panel ..."
bash "$SCRIPT_DIR/s4.1-eval.sh" "$WORK/s4.1-probe-create.js" \
    | tee -a "$RESULTS_DIR/s4.1-config-dialog.txt"

# --- step 6: the manual observation ---------------------------------------
echo
echo "==================== USER STEP (record the result) ===================="
echo "A panel named 'AeroDock Config Probe' should now be at the bottom edge."
echo "1. Enter edit mode (right-click the desktop -> Edit Panels, or the"
echo "   toolbox) OR right-click the probe panel itself."
echo "2. Look for the panel's 'Configure Panel...' / wrench control."
echo "3. QUESTION (R2): does a 'General' page with the checkbox"
echo "   'Probe dummy key' appear anywhere in that dialog?"
echo
echo "Record REACHABLE / NOT REACHABLE / BROKEN plus the observed dialog"
echo "structure in tests/s4.1/results/s4.1-config-dialog.txt (row W12)."
echo "The row stays NOT TESTED until you do."
echo
echo "Teardown (removes the probe panel and the scratch package):"
echo "  $0 --remove-teardown"
