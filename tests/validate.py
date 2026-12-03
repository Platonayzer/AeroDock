#!/usr/bin/env python3
#
# SPDX-FileCopyrightText: 2026 AeroDock contributors
# SPDX-License-Identifier: GPL-2.0-or-later
#
# AeroDock — structural validation (docs/03-verification-plan.md § 2.1).
#
# Checks the repository against the structural contract of the stages:
# P0 (applet skeleton), P1/P1.1 (basic dock, DockView extraction) and
# S0 (the org.aerodock.panel Panel containment bootstrap). Required
# files exist, the Plasma 6 metadata rules are respected, the QML entry
# points use the verified roots and imports, the KConfig XT schema is
# well-formed, and configuration keys referenced from QML exist in the
# schema.
#
# Usage:  python3 tests/validate.py        (from any directory)
# Exit code 0 = all checks passed.

from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PLUGIN_ID = "com.aerodock.plasma"
PACKAGE = ROOT / "package"

FAILURES: list[str] = []
CHECKS = 0


def check(ok: bool, label: str, detail: str = "") -> bool:
    """Record one check; print PASS/FAIL."""
    global CHECKS
    CHECKS += 1
    if ok:
        print(f"[PASS] {label}")
    else:
        print(f"[FAIL] {label}" + (f" — {detail}" if detail else ""))
        FAILURES.append(label)
    return ok


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


# ---------------------------------------------------------------- P0-01
REQUIRED_PATHS = [
    "README.md",
    "CMakeLists.txt",
    "package/metadata.json",
    "package/contents/ui/main.qml",
    "package/contents/config/main.xml",
    "docs/01-research.md",
    "docs/02-architecture.md",
    "docs/03-verification-plan.md",
    "tests/validate.py",
]

for rel in REQUIRED_PATHS:
    check((ROOT / rel).is_file(), f"P0-01 required file: {rel}")

# ---------------------------------------------------------------- P0-02
meta_path = PACKAGE / "metadata.json"
meta_ok = meta_path.is_file()
meta: dict = {}
if meta_ok:
    try:
        meta = json.loads(read(meta_path))
    except json.JSONDecodeError as exc:
        check(False, "P0-02 metadata.json parses", str(exc))

if meta:
    kplugin = meta.get("KPlugin", {})
    check(isinstance(kplugin, dict) and kplugin.get("Id") == PLUGIN_ID,
          "P0-02 KPlugin.Id", f"expected {PLUGIN_ID!r}, got {kplugin.get('Id')!r}")
    check(meta.get("KPackageStructure") == "Plasma/Applet",
          "P0-02 KPackageStructure", str(meta.get("KPackageStructure")))
    min_version = str(meta.get("X-Plasma-API-Minimum-Version", ""))
    check(min_version >= "6.0" and min_version.split(".")[0].isdigit(),
          "P0-02 X-Plasma-API-Minimum-Version >= 6.0", min_version)
    for key in ("Name", "Description", "Version", "License", "Icon"):
        check(bool(str(kplugin.get(key, ""))), f"P0-02 KPlugin.{key} non-empty")
    for forbidden in ("X-Plasma-MainScript", "X-Plasma-API"):
        check(forbidden not in meta, f"P0-02 legacy key absent: {forbidden}")
    check("ServiceTypes" not in kplugin, "P0-02 KPlugin.ServiceTypes absent")

# ---------------------------------------------------------------- P0-03
qml_path = PACKAGE / "contents" / "ui" / "main.qml"
qml = read(qml_path) if qml_path.is_file() else ""
if qml:
    check("SPDX-License-Identifier" in qml.splitlines()[2] if len(qml.splitlines()) > 2
          else "SPDX-License-Identifier" in qml, "P0-03 main.qml has SPDX header")
    check(re.search(r"^\s*PlasmoidItem\s*\{", qml, re.MULTILINE) is not None,
          "P0-03 root element is PlasmoidItem")
    check(re.search(r"^import org\.kde\.plasma\.plasmoid\s*$", qml, re.MULTILINE) is not None,
          "P0-03 imports org.kde.plasma.plasmoid (unversioned)")
    versioned = re.findall(r"^import org\.kde\.[\w.]+\s+\d+\.\d+", qml, re.MULTILINE)
    check(not versioned, "P0-03 no versioned org.kde.* imports", "; ".join(versioned))
    check(qml.count("{") == qml.count("}"), "P0-03 main.qml braces balanced",
          f"{qml.count('{')} vs {qml.count('}')}")

# ---------------------------------------------------------------- P0-04
xml_path = PACKAGE / "contents" / "config" / "main.xml"
ALLOWED_TYPES = {"Int", "Bool", "String", "StringList", "Color", "Double",
                 "Enum", "Font", "Path", "PathList", "Url", "UrlList",
                 "IntList", "LongLong", "UInt", "DateTime", "Date", "Point",
                 "Rect", "Size", "SizeList", "StringListList", "UIntList"}
config_keys: set[str] = set()

if xml_path.is_file():
    try:
        tree = ET.parse(xml_path)
        root_el = tree.getroot()
        check(root_el.tag.endswith("kcfg"), "P0-04 config root element is kcfg",
              root_el.tag)
        ns = root_el.tag.split("}")[0] + "}" if "}" in root_el.tag else ""
        entries = root_el.findall(f".//{ns}entry")
        check(bool(entries), "P0-04 schema has entries")
        bad: list[str] = []
        for entry in entries:
            name = entry.get("name", "")
            etype = entry.get("type", "")
            if not name or etype not in ALLOWED_TYPES:
                bad.append(f"{name!r}:{etype!r}")
            else:
                config_keys.add(name)
            if etype == "Int":
                d = entry.find(f"{ns}default")
                mn = entry.find(f"{ns}min")
                mx = entry.find(f"{ns}max")
                try:
                    dv = int(d.text) if d is not None and d.text else None
                    lo = int(mn.text) if mn is not None and mn.text else None
                    hi = int(mx.text) if mx is not None and mx.text else None
                    if dv is not None and lo is not None and dv < lo:
                        bad.append(f"{name}: default {dv} < min {lo}")
                    if dv is not None and hi is not None and dv > hi:
                        bad.append(f"{name}: default {dv} > max {hi}")
                    if lo is not None and hi is not None and lo > hi:
                        bad.append(f"{name}: min {lo} > max {hi}")
                except (TypeError, ValueError):
                    bad.append(f"{name}: non-integer bounds")
        check(not bad, "P0-04 all entries well-formed", "; ".join(bad))
    except ET.ParseError as exc:
        check(False, "P0-04 config XML parses", str(exc))

# ---------------------------------------------------------------- P0-05
if qml:
    referenced = set(re.findall(r"Plasmoid\.configuration\.(\w+)", qml))
    missing = sorted(ref for ref in referenced if ref not in config_keys)
    check(bool(referenced) and not missing,
          "P0-05 QML config references exist in schema",
          "; ".join(missing) or "no references found in QML")

# ---------------------------------------------------------------- P0-06
cmake_path = ROOT / "CMakeLists.txt"
if cmake_path.is_file():
    cmake = read(cmake_path)
    check("plasma_install_package" in cmake, "P0-06 CMake calls plasma_install_package")
    check("metadata.json" in cmake and "KPlugin" in cmake,
          "P0-06 CMake reads plugin id from metadata.json")

# ---------------------------------------------------------------- P0-07
for rel in ("docs/01-research.md", "docs/02-architecture.md",
            "docs/03-verification-plan.md"):
    path = ROOT / rel
    check(path.is_file() and len(read(path)) > 2000,
          f"P0-07 {rel} is non-trivial")

# ---------------------------------------------------------------- P1 (stage 1)
P1_PATHS = [
    "package/contents/ui/DockBackground.qml",
    "package/contents/ui/DockIcon.qml",
    "package/contents/ui/DockContextMenu.qml",
    "package/contents/ui/DockView.qml",
    "package/contents/ui/config.qml",
    "package/contents/ui/ConfigGeneral.qml",
    "CHANGELOG.md",
    "stages/P1-basic-dock.md",
    "stages/P1.1-dock-view.md",
    "docs/technical-decisions.md",
]

for rel in P1_PATHS:
    check((ROOT / rel).is_file(), f"P1-01 required file: {rel}")

qml_p1 = ""
for rel in ("package/contents/ui/main.qml",
            "package/contents/ui/DockView.qml",
            "package/contents/ui/DockIcon.qml",
            "package/contents/ui/DockContextMenu.qml",
            "package/contents/ui/DockBackground.qml"):
    p = ROOT / rel
    qml_p1 += read(p) if p.is_file() else ""

if qml_p1:
    check("import org.kde.taskmanager" in qml_p1,
          "P1-02 uses org.kde.taskmanager")
    check("TaskManager.TasksModel {" in qml_p1,
          "P1-02 TasksModel instantiated (ADR-002)")
    check("PlasmaCore.ToolTipArea" in qml_p1,
          "P1-02 tooltips via PlasmaCore.ToolTipArea")
    check("PlasmaExtras.Menu" in qml_p1,
          "P1-02 context menu via PlasmaExtras.Menu")
    check("requestActivate" in qml_p1 and "requestNewInstance" in qml_p1,
          "P1-02 launching via verified request* methods")
    check("requestAddLauncher" in qml_p1 and "requestRemoveLauncher" in qml_p1,
          "P1-02 pin/unpin via verified launcher API")
    check("syncLaunchers" in qml_p1 and ".move(" in qml_p1,
          "P1-02 reordering via move() + syncLaunchers()")
    check("pinnedLaunchers" in qml_p1,
          "P1-02 pinning persisted to configuration")
    check(re.search(r"sortMode:\s*TaskManager\.TasksModel\.SortManual", qml_p1) is not None,
          "P1-02 manual sort (pinned order preserved)")
    check("hideActivatedLaunchers: true" in qml_p1,
          "P1-02 dock-style task merging")
    # No versioned org.kde imports anywhere in the new UI files.
    versioned_p1 = re.findall(r"^import org\.kde\.[\w.]+\s+\d+\.\d+", qml_p1, re.MULTILINE)
    check(not versioned_p1, "P1-02 no versioned org.kde.* imports", "; ".join(versioned_p1))
    # No polling: no Timer elements in the dock UI.
    check(re.search(r"^\s*Timer\s*\{", qml_p1, re.MULTILINE) is None,
          "P1-02 no timers (event-driven, no polling)")

cfg_qml = ROOT / "package" / "contents" / "ui" / "config.qml"
if cfg_qml.is_file():
    src = read(cfg_qml)
    check("ConfigModel" in src and "ConfigCategory" in src,
          "P1-03 config.qml is a ConfigModel")

cfg_general = ROOT / "package" / "contents" / "ui" / "ConfigGeneral.qml"
if cfg_general.is_file():
    src = read(cfg_general)
    referenced_cfg = set(re.findall(r"cfg_(\w+)", src))
    missing_cfg = sorted(k for k in referenced_cfg if k not in config_keys)
    check(not missing_cfg,
          "P1-03 ConfigGeneral cfg_* keys exist in schema",
          "; ".join(missing_cfg))

# PlasmaExtras.Menu lifecycle API (libplasma qmenu.h: status + statusChanged,
# no "closed" signal). Regression guard for the bug found in the first
# on-target run (2026-11-25).
menu_qml = ROOT / "package" / "contents" / "ui" / "DockContextMenu.qml"
if menu_qml.is_file():
    menu_src = read(menu_qml)
    check("onClosed" not in menu_src,
          "P1-02 menu avoids non-existent PlasmaExtras.Menu closed signal")
    check("onStatusChanged" in menu_src and "PlasmaExtras.Menu.Closed" in menu_src,
          "P1-02 menu destroys itself via Status.Closed (upstream pattern)")

# ---------------------------------------------------------------- P1.1 (dock view extraction)
# Structural contract of the DockView boundary (TD-010): the visual dock
# is a reusable component with no applet-root dependencies; main.qml is
# the infrastructure host.
UI_DIR = PACKAGE / "contents" / "ui"
dockview_path = UI_DIR / "DockView.qml"
main_qml_src = qml if qml else ""

if dockview_path.is_file():
    dv = read(dockview_path)

    # P1.1-01: DockView exists and is the visual dock.
    check(re.search(r"^Item\s*\{", dv, re.MULTILINE) is not None,
          "P1.1-01 DockView root is a plain Item (no PlasmoidItem)")
    check("required property var tasksModel" in dv,
          "P1.1-01 DockView takes the tasks model as a required input")
    check("signal configureRequested()" in dv,
          "P1.1-01 DockView exposes configureRequested() output")

    # P1.1-02: no Plasmoid access inside the extracted view or its leaves.
    for rel in ("DockView.qml", "DockIcon.qml", "DockContextMenu.qml",
                "DockBackground.qml"):
        src = read(UI_DIR / rel)
        check(re.search(r"\bPlasmoid\.\w+", src) is None,
              f"P1.1-02 no Plasmoid.* access in {rel}")

    # P1.1-03: the view stays inside the verified Plasma 6 UI stack
    # (no versioned org.kde imports, no timers — P1-02 rules).
    versioned_dv = re.findall(r"^import org\.kde\.[\w.]+\s+\d+\.\d+", dv, re.MULTILINE)
    check(not versioned_dv, "P1.1-03 DockView has no versioned org.kde.* imports",
          "; ".join(versioned_dv))
    check(re.search(r"^\s*Timer\s*\{", dv, re.MULTILINE) is None,
          "P1.1-03 DockView has no timers (event-driven, no polling)")

    # P1.1-04: main.qml hosts DockView and supplies it with data/config.
    check("DockView {" in main_qml_src,
          "P1.1-04 main.qml hosts DockView")
    check("tasksModel: dockTasksModel" in main_qml_src,
          "P1.1-04 main.qml passes the TasksModel into DockView")
    check("edgeLocation: Plasmoid.location" in main_qml_src,
          "P1.1-04 main.qml maps the panel edge into DockView")
    check("onConfigureRequested" in main_qml_src
          and "internalAction" in main_qml_src,
          "P1.1-04 main.qml handles configureRequested via internalAction")
    for key in ("iconSize", "iconSpacing", "backgroundOpacity",
                "cornerRadius", "themeMode", "backgroundColor"):
        check(f"{key}: Plasmoid.configuration.{key}" in main_qml_src,
              f"P1.1-04 main.qml forwards configuration.{key} to DockView")

    # P1.1-05: visual pieces are children of DockView, not of main.qml.
    check("DockBackground {" in dv, "P1.1-05 DockView renders DockBackground")
    check("Repeater {" in dv and "delegate: DockIcon" in dv,
          "P1.1-05 DockView renders the icon row")
    check("DockContextMenu {" in dv,
          "P1.1-05 DockView owns the context menu component")
    check("requestActivate" in dv and "requestNewInstance" in dv,
          "P1.1-05 launch handling stays in DockView")

    # P1.1-06: infrastructure stays in the host.
    check("TaskManager.TasksModel {" in main_qml_src,
          "P1.1-06 TasksModel lives in the host (main.qml)")
    check("pinnedLaunchers" in main_qml_src,
          "P1.1-06 pinning persistence lives in the host")

# ---------------------------------------------------------------- S0 (panel bootstrap)
# Structural contract of stage S0: the new org.aerodock.panel Panel
# containment package exists alongside the P1 applet, declares itself
# correctly to Plasma 6 (KPackageStructure, X-Plasma-ContainmentType
# "Panel", minimum API version), stays minimal (no dock features yet),
# and is clearly separated from package/ (the P1 applet stays intact).
PANEL_ID = "org.aerodock.panel"
PANEL_PACKAGE = ROOT / "panel" / PANEL_ID

PANEL_PATHS = [
    "panel/org.aerodock.panel/metadata.json",
    "panel/org.aerodock.panel/contents/ui/main.qml",
]

for rel in PANEL_PATHS:
    check((ROOT / rel).is_file(), f"S0-01 required file: {rel}")

panel_meta_path = PANEL_PACKAGE / "metadata.json"
panel_meta: dict = {}
if panel_meta_path.is_file():
    try:
        panel_meta = json.loads(read(panel_meta_path))
    except json.JSONDecodeError as exc:
        check(False, "S0-02 panel metadata.json parses", str(exc))

if panel_meta:
    pk = panel_meta.get("KPlugin", {})
    check(isinstance(pk, dict) and pk.get("Id") == PANEL_ID,
          "S0-02 panel KPlugin.Id", f"expected {PANEL_ID!r}, got {pk.get('Id')!r}")
    check(panel_meta.get("KPackageStructure") == "Plasma/Applet",
          "S0-02 panel KPackageStructure", str(panel_meta.get("KPackageStructure")))
    check(panel_meta.get("X-Plasma-ContainmentType") == "Panel",
          "S0-02 panel X-Plasma-ContainmentType is Panel",
          str(panel_meta.get("X-Plasma-ContainmentType")))
    pmin = str(panel_meta.get("X-Plasma-API-Minimum-Version", ""))
    check(pmin >= "6.0" and pmin.split(".")[0].isdigit(),
          "S0-02 panel X-Plasma-API-Minimum-Version >= 6.0", pmin)
    for key in ("Name", "Description", "Version", "License"):
        check(bool(str(pk.get(key, ""))), f"S0-02 panel KPlugin.{key} non-empty")
    check("NoDisplay" not in panel_meta and "NoDisplay" not in pk,
          "S0-02 panel NoDisplay absent (panel must stay creatable)")
    for legacy in ("X-Plasma-MainScript", "X-Plasma-API"):
        check(legacy not in panel_meta, f"S0-02 panel legacy key absent: {legacy}")
    check("ServiceTypes" not in pk, "S0-02 panel KPlugin.ServiceTypes absent")

panel_qml_path = PANEL_PACKAGE / "contents" / "ui" / "main.qml"
panel_qml = read(panel_qml_path) if panel_qml_path.is_file() else ""
if panel_qml:
    check("SPDX-License-Identifier" in panel_qml,
          "S0-03 panel main.qml has SPDX header")
    check(re.search(r"^\s*ContainmentItem\s*\{", panel_qml, re.MULTILINE) is not None,
          "S0-03 panel root element is ContainmentItem")
    check(re.search(r"^\s*PlasmoidItem\s*\{", panel_qml, re.MULTILINE) is None,
          "S0-03 panel does not use PlasmoidItem")
    check(re.search(r"^import org\.kde\.plasma\.plasmoid\s*$", panel_qml,
                    re.MULTILINE) is not None,
          "S0-03 panel imports org.kde.plasma.plasmoid (unversioned)")
    versioned_s0 = re.findall(r"^import org\.kde\.[\w.]+\s+\d+\.\d+", panel_qml,
                              re.MULTILINE)
    check(not versioned_s0, "S0-03 panel has no versioned org.kde.* imports",
          "; ".join(versioned_s0))
    check(panel_qml.count("{") == panel_qml.count("}"),
          "S0-03 panel main.qml braces balanced",
          f"{panel_qml.count('{')} vs {panel_qml.count('}')}")
    # S3.1 amendment (2026-12-03): the production TasksModel integration
    # landed in the panel containment, so the former "no TaskManager
    # (deferred to later stages)" clause is replaced by its positive
    # form: the import must be the verified namespaced, versionless one
    # (identical to plasma-desktop 6.8 applets/taskmanager/qml/
    # main.qml:20). The full model contract is enforced by the S3
    # section below.
    check(re.search(r"^import org\.kde\.taskmanager as TaskManager\s*$",
                    panel_qml, re.MULTILINE) is not None,
          "S0-03 panel imports org.kde.taskmanager as TaskManager (S3.1)")
    check(re.search(r"^\s*Timer\s*\{", panel_qml, re.MULTILINE) is None,
          "S0-03 panel has no timers (S0 scope)")

# S0-04: the P1 applet and the new panel containment coexist without
# overlapping ids or destructive changes to package/.
if meta and panel_meta:
    p1_id = meta.get("KPlugin", {}).get("Id")
    panel_id = panel_meta.get("KPlugin", {}).get("Id")
    check(p1_id == PLUGIN_ID, "S0-04 P1 applet id unchanged", str(p1_id))
    check(panel_id == PANEL_ID and p1_id != panel_id,
          "S0-04 panel and applet ids are distinct",
          f"{p1_id!r} vs {panel_id!r}")
check(meta_path.is_file() and qml_path.is_file(),
      "S0-04 P1 package still present (no destructive changes)")

# ---------------------------------------------------------------- S1 (runtime validation kit)
# Structural contract of stage S1: the runtime validation kit for the
# org.aerodock.panel Panel containment exists and is safe by construction.
# S1 is a validation stage (no dock features): the kit must back up the
# Plasma configuration before any panel test, must guard every removal
# against the containment plugin id, must use only verified scripting-API
# values, and must not introduce the forbidden "CustomPanel" literal.
S1_DIR = ROOT / "tests" / "s1"
S1_JS_DIR = S1_DIR / "js"

S1_REQUIRED = [
    "tests/s1/README.md",
    "tests/s1/s1-backup-config.sh",
    "tests/s1/s1-env-collect.sh",
    "tests/s1/s1-verify-package.sh",
    "tests/s1/s1-eval.sh",
    "tests/s1/s1-list-panels.sh",
    "tests/s1/s1-create-test-panel.sh",
    "tests/s1/s1-remove-test-panel.sh",
    "tests/s1/s1-restart-plasmashell.sh",
    "tests/s1/s1-collect-logs.sh",
    "tests/s1/js/s1-inspect-panels.js",
    "tests/s1/js/s1-create-test-panel.js",
    "tests/s1/js/s1-remove-test-panel.js",
    "S1_REPORT.md",
]

for rel in S1_REQUIRED:
    check((ROOT / rel).is_file(), f"S1-01 required file: {rel}")

gitignore = read(ROOT / ".gitignore") if (ROOT / ".gitignore").is_file() else ""
check("tests/s1/results/" in gitignore,
      "S1-01 .gitignore ignores the kit results directory")

# S1-02: kit shell scripts are safe by construction (shebang + strict mode).
S1_SHELL = [rel for rel in S1_REQUIRED if rel.endswith(".sh")]
for rel in S1_SHELL:
    src = read(ROOT / rel)
    check(src.startswith("#!"), f"S1-02 {rel} has a shebang")
    check(any(line.startswith("set -e") for line in src.splitlines()[:25]),
          f"S1-02 {rel} uses strict mode (set -e)")

# S1-03: the backup script protects both Plasma config files and never
# overwrites an existing backup.
backup_src = read(S1_DIR / "s1-backup-config.sh")
check("plasmashellrc" in backup_src
      and "plasma-org.kde.plasma.desktop-appletsrc" in backup_src,
      "S1-03 backup covers both Plasma config files")
check("date +" in backup_src and ".bak" in backup_src,
      "S1-03 backup uses timestamped file names")
check("-e \"$dst\"" in backup_src and "cp -a" in backup_src,
      "S1-03 backup never overwrites an existing backup")

# S1-04: removal is guarded — only org.aerodock.panel containments may go.
remove_sh = read(S1_DIR / "s1-remove-test-panel.sh")
check("kreadconfig6" in remove_sh and "--group Containments" in remove_sh,
      "S1-04 removal verifies the containment plugin via kreadconfig6")
check('!="org.aerodock.panel" ]' in remove_sh and "REFUSED" in remove_sh,
      "S1-04 removal refuses non-AeroDock containments")
remove_js = read(S1_JS_DIR / "s1-remove-test-panel.js")
check("panelById" in remove_js and ".remove()" in remove_js,
      "S1-04 removal JS removes by panelById(id).remove()")
check("__PANEL_ID__" in remove_js and not re.search(r"panelById\(\d", remove_js),
      "S1-04 removal JS is id-templated (no hardcoded ids)")

# S1-05: the kit uses the verified scripting API only.
eval_sh = read(S1_DIR / "s1-eval.sh")
check("org.kde.PlasmaShell.evaluateScript" in eval_sh,
      "S1-05 eval uses the org.kde.PlasmaShell.evaluateScript DBus method")
create_js = read(S1_JS_DIR / "s1-create-test-panel.js")
check('new Panel("org.aerodock.panel")' in create_js,
      "S1-05 creation uses new Panel(\"org.aerodock.panel\")")
inspect_js = read(S1_JS_DIR / "s1-inspect-panels.js")
check("knownPanelTypes" in inspect_js and "panels()" in inspect_js,
      "S1-05 inspection enumerates panels() and knownPanelTypes")
for rel in ("js/s1-inspect-panels.js", "js/s1-create-test-panel.js",
            "js/s1-remove-test-panel.js"):
    src = read(S1_JS_DIR / rel.split("/")[-1])
    check(src.count("{") == src.count("}"),
          f"S1-05 {rel} braces balanced",
          f"{src.count('{')} vs {src.count('}')}")
    check("[AERODOCK-S1]" in src,
          f"S1-05 {rel} tags print() output with [AERODOCK-S1]")
kit_js = inspect_js + create_js + remove_js
check('"FitContent"' not in kit_js and '"dodge"' not in kit_js
      and '"Fit"' not in kit_js,
      "S1-05 kit JS uses only verified string values (no FitContent/dodge)")

# S1-06: the forbidden "CustomPanel" literal appears nowhere.
for rel in ("panel/org.aerodock.panel/metadata.json",
            "panel/org.aerodock.panel/contents/ui/main.qml",
            "tests/s1/js/s1-inspect-panels.js",
            "tests/s1/js/s1-create-test-panel.js",
            "tests/s1/js/s1-remove-test-panel.js"):
    check("CustomPanel" not in read(ROOT / rel),
          f"S1-06 no CustomPanel literal in {rel}")

# S1-07: the restart script asks before touching the session.
restart_sh = read(S1_DIR / "s1-restart-plasmashell.sh")
check("read -r -p" in restart_sh and "[y/N]" in restart_sh,
      "S1-07 restart requires explicit confirmation")
check("systemctl --user restart" in restart_sh
      and "plasmashell --replace" in restart_sh,
      "S1-07 restart checks the systemd unit and falls back to --replace")

# S1-08: S1_REPORT.md carries the runtime test matrix contract.
s1_report_path = ROOT / "S1_REPORT.md"
if s1_report_path.is_file():
    rep = read(s1_report_path)
    for marker in ("13.1", "13.2", "13.3", "13.4", "13.5", "13.6", "13.7",
                   "Test matrix", "USER CONFIRMATION", "NOT TESTED"):
        check(marker in rep, f"S1-08 S1_REPORT.md contains '{marker}'")
    check(re.search(r"S1 (PASSED|PASSED WITH MINOR ISSUES|BLOCKED|FAILED)",
                    rep) is not None,
          "S1-08 S1_REPORT.md states one of the four verdicts")

# ---------------------------------------------------------------- S2 (dock geometry)
# Structural contract of stage S2: the panel containment reports a
# content-driven preferred length, disables the system panel background
# and draws its own, and the geometry kit configures the native
# PanelView through the verified scripting API only. No fill-mode
# layouts (they would defeat fit-content), no timers/processes. (The
# former "no TaskManager yet (S3)" clause was superseded by the S3
# section in S3.1.)
S2_DIR = ROOT / "tests" / "s2"
S2_JS_DIR = S2_DIR / "js"
S2_PANEL_QML = ROOT / "panel" / "org.aerodock.panel" / "contents" / "ui" / "main.qml"

S2_REQUIRED = [
    "tests/s2/README.md",
    "tests/s2/s2-eval.sh",
    "tests/s2/s2-configure-geometry.sh",
    "tests/s2/s2-create-dock.sh",
    "tests/s2/s2-verify-config.sh",
    "tests/s2/js/s2-configure-geometry.js",
    "tests/s2/js/s2-create-dock.js",
    "tests/s2/js/s2-inspect-geometry.js",
    "S2_REPORT.md",
]

for rel in S2_REQUIRED:
    check((ROOT / rel).is_file(), f"S2-01 required file: {rel}")

s2_gitignore = read(ROOT / ".gitignore") if (ROOT / ".gitignore").is_file() else ""
check("tests/s2/results/" in s2_gitignore,
      "S2-01 .gitignore ignores the S2 kit results directory")

# S2-02: the panel QML keeps the containment contract and the geometry model.
if S2_PANEL_QML.is_file():
    s2qml = read(S2_PANEL_QML)

    check(re.search(r"^ContainmentItem \{", s2qml, re.M) is not None,
          "S2-02 panel root is still ContainmentItem (S0 contract kept)")
    check("PlasmoidItem" not in s2qml, "S2-02 no PlasmoidItem in the panel")
    check("Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground" in s2qml,
          "S2-02 system panel background disabled via NoBackground")
    check(re.search(r"Layout\.preferredWidth:", s2qml) is not None,
          "S2-02 preferred length reported via Layout.preferredWidth")
    check(re.search(r"Layout\.preferredHeight:", s2qml) is not None,
          "S2-02 preferred thickness reported via Layout.preferredHeight")
    # RUNTIME FIX (2026-11-29): after the S2 acceptance screenshot showed
    # the window spanning the whole screen, fillWidth/fillHeight must be
    # EXPLICITLY false (the stock panel uses an explicit boolean binding
    # too; a merely-unset attached property is not enough in every
    # restore/startup ordering).
    check(re.search(r"Layout\.fillWidth:\s*false", s2qml) is not None,
          "S2-02 Layout.fillWidth explicitly false (unset/true lets "
          "views/Panel.qml feed the screen width into panel.length)")
    check(re.search(r"Layout\.fillHeight:\s*false", s2qml) is not None,
          "S2-02 Layout.fillHeight explicitly false")
    check(re.search(r"Layout\.fillWidth:\s*true", s2qml) is None,
          "S2-02 Layout.fillWidth is never true")
    check(re.search(r"Layout\.fillHeight:\s*true", s2qml) is None,
          "S2-02 Layout.fillHeight is never true")
    check(s2qml.count("{") == s2qml.count("}"),
          "S2-02 panel QML braces balanced",
          f"{s2qml.count('{')} vs {s2qml.count('}')}")
    # S3.1 amendment (2026-12-03): the former "no TaskManager in the
    # panel (deferred to S3)" clause is superseded by the S3 section
    # below — the TasksModel integration IS the S3.1 contract. The
    # S2 geometry rules of this section keep holding WITH the model
    # present (re-checked against the same file here; the S3-10 checks
    # additionally pin the content-driven sizing chain).
    check(not re.search(r"\bTimer\b", s2qml), "S2-02 no timers in the panel")
    check("radius:" in s2qml, "S2-02 own rounded background drawn")
    check("verticalPanel" in s2qml,
          "S2-02 orientation-dependent sizing is isolated in one property")
    # S2-KIT-V3 (2026-12-02, user report "tiles stick out / do not adapt
    # to the panel size"): the placeholder tiles must be ADAPTIVE —
    # derived from the containment thickness axis, never a fixed edge.
    # A fixed 48px tile overflows a thinner window and is merely covered
    # by a thicker one (measured on the acceptance screenshots).
    check("S2-KIT-V3" in s2qml,
          "S2-02 panel QML carries the kit-version banner S2-KIT-V3")
    check("tileEdge" in s2qml,
          "S2-02 adaptive tile edge property present (tileEdge)")
    check(re.search(r"placeholderMaxSize", s2qml) is not None,
          "S2-02 tile edge clamped by placeholderMaxSize (48px cap)")
    check(re.search(r"Math\.\s*min\(\s*placeholderMaxSize", s2qml) is not None,
          "S2-02 tileEdge = min(placeholderMaxSize, available) — follows the panel thickness")
    check(re.search(r"property real tileEdge", s2qml) is not None,
          "S2-02 tileEdge is a computed property (re-evaluates on resize)")
    # The content row must NOT be an anchors.fill RowLayout: Qt Layouts
    # distribute extra width evenly across cells, which scattered the
    # tiles across a too-wide window (D3 of the 2026-11-29 analysis).
    check(re.search(r"RowLayout\s*\{", s2qml) is None,
          "S2-02 content row is NOT a RowLayout (no equal-cell stretching)")
    check(re.search(r"anchors\.centerIn:\s*parent", s2qml) is not None,
          "S2-02 content row is centered (anchors.centerIn), not stretched")

# S2-03: the geometry kit uses only verified scripting-API values.
s2_cfg_js = read(S2_JS_DIR / "s2-configure-geometry.js") if (S2_JS_DIR / "s2-configure-geometry.js").is_file() else ""
s2_create_js = read(S2_JS_DIR / "s2-create-dock.js") if (S2_JS_DIR / "s2-create-dock.js").is_file() else ""
s2_kit_js = s2_cfg_js + s2_create_js

check('"FitContent"' not in s2_kit_js and '"Fit"' not in s2_kit_js
      and '"dodge"' not in s2_kit_js,
      "S2-03 kit JS uses only verified string values (fit, none, ...)")
check('p.lengthMode = "fit"' in s2_kit_js,
      "S2-03 lengthMode set to the verified value \"fit\"")
check('p.alignment = "center"' in s2_kit_js,
      "S2-03 alignment set to the verified value \"center\"")
check('p.location = "bottom"' in s2_kit_js,
      "S2-03 location set to the verified value \"bottom\"")
check("p.floating = true" in s2_kit_js, "S2-03 floating enabled")
check('p.hiding = "none"' in s2_kit_js,
      "S2-03 hiding set to the verified value \"none\" (always visible)")
# RUNTIME FIX (2026-11-29): the window thickness is owned by Plasma
# (PanelView::setThickness; QML Layout.preferredHeight does not control
# it), so the kit must set the scripting `height` property explicitly —
# otherwise the 48px placeholder tiles are clipped by the default ~44px
# window (verified on the acceptance screenshot).
check(re.search(r"p\.height = 64", s2_kit_js) is not None,
      "S2-03 window thickness set via scripting height (48px tile target)")

# S2-04: the kit is safe by construction.
check(".type === \"org.aerodock.panel\"" in s2_cfg_js,
      "S2-04 configure targets panels by type (no guessed ids)")
check("REFUSED" in s2_cfg_js and "targets.length > 1" in s2_cfg_js,
      "S2-04 configure refuses ambiguous multiple AeroDock panels")
check("REFUSED" in s2_create_js and "already" in s2_create_js,
      "S2-04 create refuses when an AeroDock panel already exists")
check('new Panel("org.aerodock.panel")' in s2_create_js,
      "S2-04 creation uses new Panel(\"org.aerodock.panel\")")
for rel in ("js/s2-configure-geometry.js", "js/s2-create-dock.js",
            "js/s2-inspect-geometry.js"):
    src = read(S2_JS_DIR / rel.split("/")[-1])
    check(src.count("{") == src.count("}"),
          f"S2-04 {rel} braces balanced",
          f"{src.count('{')} vs {src.count('}')}")
    check("[AERODOCK-S2]" in src,
          f"S2-04 {rel} tags print() output with [AERODOCK-S2]")

# S2-05: kit shell scripts are safe by construction.
for rel in ("s2-eval.sh", "s2-configure-geometry.sh",
            "s2-create-dock.sh", "s2-verify-config.sh"):
    src = read(S2_DIR / rel)
    check(src.startswith("#!"), f"S2-05 {rel} has a shebang")
    check(any(line.startswith("set -e") for line in src.splitlines()[:25]),
          f"S2-05 {rel} uses strict mode (set -e)")

# S2-06: every mutating S2 script backs up the Plasma configuration first.
for rel, marker in (("s2-configure-geometry.sh", "s1-backup-config.sh"),
                    ("s2-create-dock.sh", "s1-backup-config.sh")):
    check(marker in read(S2_DIR / rel),
          f"S2-06 {rel} runs the S1 config backup first")

# S2-07: the verify script reads both runtime and persisted evidence.
s2_verify_sh = read(S2_DIR / "s2-verify-config.sh")
check("s2-inspect-geometry.js" in s2_verify_sh,
      "S2-07 verify collects runtime scripting evidence")
check("kreadconfig6" in s2_verify_sh and "--group PlasmaViews" in s2_verify_sh,
      "S2-07 verify reads persisted [PlasmaViews][Panel N] entries")

# S2-08: S2_REPORT.md carries the stage contract.
s2_report_path = ROOT / "S2_REPORT.md"
if s2_report_path.is_file():
    rep2 = read(s2_report_path)
    for marker in ("14.1", "14.2", "14.3", "14.4", "14.5", "14.6", "14.7",
                   "14.8", "14.10", "NOT TESTED"):
        check(marker in rep2, f"S2-08 S2_REPORT.md contains '{marker}'")
    check(re.search(r"S2 (PASSED|PASSED WITH MINOR ISSUES|BLOCKED|FAILED)",
                    rep2) is not None,
          "S2-08 S2_REPORT.md states one of the four verdicts")

# S2-09: kit files carry the S2-KIT-V3 version banner (2026-12-02).
# The user twice received a stale pre-fix kit (downloaded archives did
# not match the fixed branch); every mutating/verifying kit file now
# declares its version so a stale kit is identifiable at a glance.
for rel, src in (("js/s2-configure-geometry.js", s2_cfg_js),
                 ("js/s2-create-dock.js", s2_create_js),
                 ("s2-verify-config.sh", read(S2_DIR / "s2-verify-config.sh")),
                 ("s2-configure-geometry.sh",
                  read(S2_DIR / "s2-configure-geometry.sh"))):
    check("S2-KIT-V3" in src,
          f"S2-09 {rel} carries the kit-version banner S2-KIT-V3")

# ---------------------------------------------------------------- S3 (model integration, S3.1)
# Structural contract of stage S3.1: production TasksModel configuration
# and pinned-launcher persistence (S3_IMPLEMENTATION_PLAN § 6.2, § 8,
# § 10.6; S3.1_REPORT.md). Exactly one TasksModel lives in the panel
# containment host, configured with the dock semantics; the pin list
# persists through KConfig XT (group Pinned, key pinnedLaunchers,
# StringList) and is kept in two-way sync with TasksModel.launcherList;
# the view is attached only after the initial model configuration; the
# S2 geometry chain is preserved; no timers, no polling, no parallel
# launcher arrays; the P1 applet under package/ is untouched (S3.1 adds
# launchInPlace ONLY in the panel — P1's documented omission stays
# as-is in the preserved legacy product).
S3_DIR = ROOT / "tests" / "s3.1"
PANEL_MAIN_QML = PANEL_PACKAGE / "contents" / "ui" / "main.qml"
PANEL_SCHEMA = PANEL_PACKAGE / "contents" / "config" / "main.xml"
s3qml = read(PANEL_MAIN_QML) if PANEL_MAIN_QML.is_file() else ""

S3_REQUIRED = [
    "panel/org.aerodock.panel/contents/config/main.xml",
    "tests/s3.1/README.md",
    "tests/s3.1/s3.1-verify-pinned.sh",
    "tests/s3.1/s3.1-seed-pinned.sh",
    "S3.1_REPORT.md",
]

for rel in S3_REQUIRED:
    check((ROOT / rel).is_file(), f"S3-01 required file: {rel}")

# S3-02: the panel KConfig XT schema — group [Pinned], entry
# pinnedLaunchers of type StringList, minimal (no unrelated keys), and
# an EMPTY default (no silent preinstalled pins).
panel_config_keys: set[str] = set()
if PANEL_SCHEMA.is_file():
    try:
        tree3 = ET.parse(PANEL_SCHEMA)
        r3 = tree3.getroot()
        ns3 = r3.tag.split("}")[0] + "}" if "}" in r3.tag else ""
        check(r3.tag.endswith("kcfg"), "S3-02 panel schema root element is kcfg",
              r3.tag)
        groups3 = [g.get("name") for g in r3.findall(f"{ns3}group")]
        check(groups3 == ["Pinned"],
              "S3-02 panel schema has exactly one group 'Pinned'", str(groups3))
        entries3 = [e for g in r3.findall(f"{ns3}group")
                    if g.get("name") == "Pinned" for e in g.findall(f"{ns3}entry")]
        entry_names3 = [e.get("name") for e in entries3]
        check(entry_names3 == ["pinnedLaunchers"],
              "S3-02 single entry 'pinnedLaunchers' (minimal schema)",
              str(entry_names3))
        pin3 = entries3[0] if entries3 else None
        check(pin3 is not None and pin3.get("type") == "StringList",
              "S3-02 pinnedLaunchers is a StringList",
              pin3.get("type") if pin3 is not None else "-")
        check(pin3 is not None and pin3.find(f"{ns3}label") is not None,
              "S3-02 pinnedLaunchers carries a label")
        default3 = pin3.find(f"{ns3}default") if pin3 is not None else None
        check(default3 is not None and not (default3.text or "").strip(),
              "S3-02 pinnedLaunchers default is empty (no preinstalled pins)")
        panel_config_keys.update(entry_names3)
    except ET.ParseError as exc:
        check(False, "S3-02 panel schema parses as XML", str(exc))

# S3-03: configuration access from the containment host.
if s3qml:
    check("Plasmoid.configuration.pinnedLaunchers" in s3qml,
          "S3-03 QML accesses Plasmoid.configuration.pinnedLaunchers")
    referenced3: set[str] = set()
    for m in re.finditer(r"Plasmoid\.configuration\.(\w+)", s3qml):
        # Exclude method calls on the property map (e.g. writeConfig()):
        # a config key reference is followed by anything but "(".
        if m.end() < len(s3qml) and s3qml[m.end()] == "(":
            continue
        referenced3.add(m.group(1))
    missing3 = sorted(k for k in referenced3 if k not in panel_config_keys)
    check(bool(referenced3) and not missing3,
          "S3-03 every config key referenced in panel QML exists in the panel schema",
          "; ".join(missing3))

# S3-04: exactly ONE production TasksModel, owned by the containment
# root; no internal libtaskmanager types (not QML elements in 6.8);
# no ListView (plan § 5.2 — Repeater only).
if s3qml:
    decls3 = re.findall(r"^\s*TaskManager\.TasksModel\s*\{", s3qml, re.M)
    check(len(decls3) == 1,
          "S3-04 exactly one TaskManager.TasksModel in the panel host",
          f"found {len(decls3)}")
    for f in sorted((PANEL_PACKAGE / "contents" / "ui").glob("*.qml")):
        if f == PANEL_MAIN_QML:
            continue
        other3 = read(f)
        check("org.kde.taskmanager" not in other3,
              f"S3-04 no taskmanager import outside main.qml ({f.name})")
        check("TasksModel" not in other3,
              f"S3-04 no model instantiation outside main.qml ({f.name})")
    internal3 = [t for t in ("WindowTasksModel", "LauncherTasksModel",
                             "StartupTasksModel", "WaylandTasksModel",
                             "WaylandStartupTasksModel", "TaskFilterProxyModel",
                             "TaskGroupingProxyModel", "ConcatenateTasksProxyModel",
                             "FlattenTaskGroupsProxyModel")
                 if re.search(rf"TaskManager\.{t}\b", s3qml)]
    check(not internal3,
          "S3-04 no internal libtaskmanager types instantiated (not QML elements in 6.8)",
          "; ".join(internal3))
    check(re.search(r"^\s*ListView\s*\{", s3qml, re.M) is None,
          "S3-04 no ListView in the panel (Repeater only, plan § 5.2)")

# S3-05: the production model configuration (plan § 6.2 — dock semantics).
if s3qml:
    check(re.search(r"sortMode:\s*TaskManager\.TasksModel\.SortManual\b", s3qml) is not None,
          "S3-05 sortMode: SortManual (the pin order is the user order)")
    check("separateLaunchers: true" in s3qml,
          "S3-05 separateLaunchers: true (pinned section stays leading)")
    check("launchInPlace: true" in s3qml,
          "S3-05 launchInPlace: true (running pinned app keeps its slot — plan § 9.1)")
    check("hideActivatedLaunchers: true" in s3qml,
          "S3-05 hideActivatedLaunchers: true (launcher hidden while its app runs)")
    check("taskReorderingEnabled: true" in s3qml,
          "S3-05 taskReorderingEnabled: true (gate for the future reorder UI)")
    check(re.search(r"groupMode:\s*TaskManager\.TasksModel\.GroupApplications\b", s3qml) is not None,
          "S3-05 groupMode: GroupApplications (multi-window apps collapse)")
    check("groupInline: false" in s3qml,
          "S3-05 groupInline: false (tree groups, no flatten proxy)")
    check(re.search(r"filterBy\w+:\s*true", s3qml) is None,
          "S3-05 no filter enabled (desktop/screen/activity filters arrive config-gated in S4)")

# S3-06: the two-way pinnedLaunchers ⇄ launcherList sync (plan § 8.3).
if s3qml:
    check(re.search(r"onLauncherListChanged\s*:", s3qml) is not None,
          "S3-06 model→config: onLauncherListChanged handler present")
    check(re.search(r"Plasmoid\.configuration\.pinnedLaunchers\s*=\s*launcherList",
                    s3qml) is not None,
          "S3-06 model→config writes the model list into the configuration")
    check(re.search(r"launcherList\s*=\s*Plasmoid\.configuration\.pinnedLaunchers",
                    s3qml) is not None,
          "S3-06 config→model (startup): launcherList loaded from configuration")
    check("target: Plasmoid.configuration" in s3qml
          and "function onPinnedLaunchersChanged()" in s3qml,
          "S3-06 config→model (external): Connections onPinnedLaunchersChanged")
    check("Plasmoid.configuration.writeConfig()" in s3qml,
          "S3-06 persistence is deterministic (writeConfig after the model→config write)")

# S3-07: initialization order — the view is attached only AFTER the
# persisted launcher list is applied (plan § 10.6, upstream pattern).
if s3qml:
    check("dockRepeater" in s3qml, "S3-07 the dock Repeater is named (dockRepeater)")
    check(re.search(r"dockRepeater\.model\s*=\s*tasksModel", s3qml) is not None,
          "S3-07 Repeater model assigned imperatively (in Component.onCompleted)")
    check(re.search(r"model:\s*tasksModel", s3qml) is None,
          "S3-07 Repeater model is NOT a declarative binding (churn control)")
    load_pos3 = s3qml.find("launcherList = Plasmoid.configuration.pinnedLaunchers")
    attach_pos3 = s3qml.find("dockRepeater.model = tasksModel")
    check(load_pos3 != -1 and attach_pos3 != -1 and load_pos3 < attach_pos3,
          "S3-07 launcherList is applied BEFORE the view is attached")

# S3-08: no third representation of the pin list (plan § 8.6).
if s3qml:
    check(re.search(r"^\s*property\s+(var|list\s*<[^>]+>)\s+\w*(pin|launcher)\w*\s*:",
                    s3qml, re.I | re.M) is None,
          "S3-08 no parallel JS array property for pins/launchers")
    for f in sorted((PANEL_PACKAGE / "contents" / "ui").glob("*.qml")):
        if f != PANEL_MAIN_QML:
            check("pinnedLaunchers" not in read(f),
                  f"S3-08 pinnedLaunchers referenced only in the host ({f.name})")

# S3-09: event-driven contract and P1 preservation. The "launchInPlace"
# tripwire: the S3.1 correction exists ONLY in the panel package — if
# it ever appears in package/, the P1 applet was modified by a later
# stage without its own review (P1 stays the preserved legacy product;
# its omission is documented in S3_IMPLEMENTATION_PLAN § 9.1).
if s3qml:
    check(re.search(r"^\s*Timer\s*\{", s3qml, re.M) is None,
          "S3-09 no Timer in the panel QML (event-driven only)")
    p1_main3 = PACKAGE / "contents" / "ui" / "main.qml"
    if p1_main3.is_file():
        check("launchInPlace" not in read(p1_main3),
              "S3-09 P1 applet untouched (launchInPlace exists only in the panel package)")

# S3-10: S2 geometry preservation with the model present (plan § 10.5;
# the S2-02 section re-verifies the geometry rules against the same file).
if s3qml:
    check("dockRow.implicitWidth + 2 * internalMargin" in s3qml,
          "S3-10 content-driven width chain intact "
          "(dockRow.implicitWidth → Layout.preferredWidth)")
    check("placeholderCount" not in s3qml,
          "S3-10 fixed placeholder tile count removed (the Repeater is model-driven)")
    check(re.search(r"width:\s*root\.tileEdge", s3qml) is not None
          and re.search(r"height:\s*root\.tileEdge", s3qml) is not None,
          "S3-10 delegate keeps the adaptive tileEdge sizing")

# S3-11: the S3.1 runtime kit is safe by construction (S1-02/S2-05/S2-06
# conventions).
for rel in ("s3.1-verify-pinned.sh", "s3.1-seed-pinned.sh"):
    kit_path3 = S3_DIR / rel
    if kit_path3.is_file():
        kit_src3 = read(kit_path3)
        check(kit_src3.startswith("#!"), f"S3-11 {rel} has a shebang")
        check(any(line.startswith("set -e") for line in kit_src3.splitlines()[:25]),
              f"S3-11 {rel} uses strict mode (set -e)")
        check("[AERODOCK-S3.1]" in kit_src3,
              f"S3-11 {rel} tags output with [AERODOCK-S3.1]")
seed_path3 = S3_DIR / "s3.1-seed-pinned.sh"
if seed_path3.is_file():
    seed_src3 = read(seed_path3)
    check("s1-backup-config.sh" in seed_src3,
          "S3-11 the mutating kit script backs up the config first (S2-06 convention)")
    check("org.aerodock.panel" in seed_src3 and "REFUSED" in seed_src3,
          "S3-11 seeding is guarded (only the verified AeroDock containment)")

# S3-12: S3.1_REPORT.md carries the stage contract (S1-08/S2-08 pattern).
s3_report_path = ROOT / "S3.1_REPORT.md"
if s3_report_path.is_file():
    rep3 = read(s3_report_path)
    for marker in ("TasksModel", "pinnedLaunchers", "launcherList",
                   "Synchronization", "Initialization order",
                   "Static", "Runtime", "NOT TESTED", "USER CONFIRMATION"):
        check(marker in rep3, f"S3-12 S3.1_REPORT.md contains '{marker}'")
    check(re.search(r"S3\.1 (PASSED|PASSED WITH MINOR ISSUES|BLOCKED|FAILED)",
                    rep3) is not None,
          "S3-12 S3.1_REPORT.md states one of the four verdicts")

# ---------------------------------------------------------------- summary
print()
if FAILURES:
    print(f"FAILED: {len(FAILURES)} of {CHECKS} checks failed:")
    for failure in FAILURES:
        print(f"  - {failure}")
    sys.exit(1)
print(f"OK: all {CHECKS} checks passed.")
