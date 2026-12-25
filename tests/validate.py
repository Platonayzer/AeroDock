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
# S3.2 amendment (2026-12-05): the S3.2 baseline full-tree run found this
# check red on main (and on the S3.1 branch tip — identical files): the
# shipped guard has read `!= "org.aerodock.panel"` (with a space) since
# the S2-era commits, while the literal below expected
# `!="org.aerodock.panel" ]` (no space) and therefore never matched it.
# The script and its guard are correct and stay unchanged; only the
# expected literal is widened to the spacing-agnostic regex. The check's
# intent is unchanged: guard present + REFUSED refusal path.
check(re.search(r'!=\s*"org\.aerodock\.panel"', remove_sh) is not None
      and "REFUSED" in remove_sh,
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
    # DATED AMENDMENT (2026-12-25, S4.2 compositor blur edition): the
    # hint flips from NoBackground to TranslucentBackground. With
    # NoBackground, PanelView::updateMask() UNCONDITIONALLY disabled
    # KWin blur-behind for this window (verified, plasma-workspace
    # 6.8.4 panelview.cpp:1378-1382; re-verified against master
    # shell/panelview.cpp), and without compositor blur a Wayland
    # panel cannot show the wallpaper under its glass — the reported
    # S4.2 defect. TranslucentBackground keeps the shell's translucent
    # panel background (and its blur mask) under the dock; the glass
    # component runs at the blur translucency. See the backgroundHints
    # block in main.qml and S4.2_COMPOSITOR_BLUR_REPORT.md.
    check("Plasmoid.backgroundHints: PlasmaCore.Types.TranslucentBackground"
          in s2qml,
          "S2-02 system panel background TRANSLUCENT (the S4.2 compositor "
          "blur amendment; NoBackground unconditionally disabled KWin "
          "blur-behind)")
    check("Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground"
          not in s2qml,
          "S2-02 the NoBackground hint line is fully retired (blur-behind "
          "enabled — the S4.2 compositor blur amendment; the comments "
          "keep the mechanism history)")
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
    # S4.2 amendment (2026-12-23): the own rounded background moved from
    # the inline S2/S3 Rectangle into the layered GlassSurface component
    # (the stage swapped the background block for a GlassSurface
    # instance). The pin follows the radius into the component — the
    # intent (an own rounded background, the S2 radius clamp kept) is
    # unchanged and now covers the whole surface stack.
    s2_glass_qml_path = (ROOT / "panel" / "org.aerodock.panel" /
                         "contents" / "ui" / "GlassSurface.qml")
    s2_glass_qml = (read(s2_glass_qml_path)
                    if s2_glass_qml_path.is_file() else "")
    check("radius:" in s2qml or "radius:" in s2_glass_qml,
          "S2-02 own rounded background drawn "
          "(S4.2 amendment: the radius lives in GlassSurface.qml)")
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
    # S3.2 amendment (2026-12-05): the S2-KIT-V3 clamp constant was renamed
    # placeholderMaxSize -> iconSize by the S3.2 delegate swap (the tiles
    # carry real application icons now; the rename is prescribed by plan
    # § 14/S3.2 and § 10.5 rule 3, which keep the adaptive clamp and the
    # 48px cap — S4 will make it config-driven). The clamp semantics are
    # unchanged; only the constant's name reflects the real content.
    check(re.search(r"\biconSize\b", s2qml) is not None,
          "S2-02 tile edge clamped by iconSize "
          "(48px cap; S3.2 rename of the S2 placeholder constant)")
    check(re.search(r"Math\.\s*min\(\s*iconSize", s2qml) is not None,
          "S2-02 tileEdge = min(iconSize, available) — follows the panel thickness")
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
#
# S3.4 AMENDMENT (2026-12-05): stage S3.4 added the context-menu
# component (TaskContextMenu.qml), which imports org.kde.taskmanager
# for the ROLE ENUM VALUES (AbstractTasksModel.LauncherUrlWithoutIcon —
# the same namespace TaskTools.js imports for the same reason) but
# instantiates no model. The single-TasksModel rule is untouched and
# is re-asserted — stricter — by S3.4-02 below (no model instantiation
# pattern in the menu file at all); the import-only carve-out is
# scoped to exactly this one file.
if s3qml:
    decls3 = re.findall(r"^\s*TaskManager\.TasksModel\s*\{", s3qml, re.M)
    check(len(decls3) == 1,
          "S3-04 exactly one TaskManager.TasksModel in the panel host",
          f"found {len(decls3)}")
    for f in sorted((PANEL_PACKAGE / "contents" / "ui").glob("*.qml")):
        if f == PANEL_MAIN_QML or f.name == "TaskContextMenu.qml":
            continue   # host: the one model; menu: role enums only (S3.4-02)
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
    # S4.1 amendment (2026-12-18): the content-driven width chain moves
    # to its SUPERVISED form — the research § 4.2.2 prescribed replacing
    # the raw dockRow.implicitWidth report with the computed ladder
    # request (requestLength = n·hostFit.tile + (n−1)·hostFit.spacing +
    # 2·internalMargin, n = model count). The intent (content-driven
    # length) is preserved and tightened: the request is now also
    # screen-bound (never overflow).
    check("n * hostFit.tile + (n - 1) * hostFit.spacing" in s3qml
          and "+ 2 * internalMargin" in s3qml,
          "S3-10 content-driven width chain intact "
          "(the S4.1 ladder request → Layout.preferredWidth)")
    check("placeholderCount" not in s3qml,
          "S3-10 fixed placeholder tile count removed (the Repeater is model-driven)")
    # S4.1 amendment (2026-12-18): the delegate is now sized by effTile —
    # the S4.1 RESPONSIVE effective tile (min(tileEdge, fitTile)) derived
    # from this same adaptive tileEdge (see the S4.1 section below). The
    # adaptivity is strengthened, not weakened: tileEdge stays the base
    # and remains pinned by S2-02/S3.6-08; the S4.1-05 checks additionally
    # pin that every delegate takes the same uniform effTile slot.
    check(re.search(r"width:\s*root\.effTile", s3qml) is not None
          and re.search(r"height:\s*root\.effTile", s3qml) is not None,
          "S3-10 delegate keeps the adaptive sizing "
          "(S4.1: the responsive root.effTile derived from tileEdge)")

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

# ---------------------------------------------------------------- S3.2 (task icons & state indicators)
# Structural contract of stage S3.2: the placeholder tiles are replaced
# by the real TaskIcon delegate fed by the single TasksModel's verified
# roles (S3_IMPLEMENTATION_PLAN § 10.3, § 10.5, § 14/S3.2): themed icons
# from the `decoration` role, restrained indicators for the states the
# model actually exposes, lazy startup feedback, an empty-state hint,
# and the S2 geometry chain plus the whole S3.1 model/persistence
# contract kept intact (the S3-01…S3-12 section re-runs against the
# same file). No interaction handlers (S3.3+), no second model, no
# parallel application list, no timers, no polling.
PANEL_UI_DIR = PANEL_PACKAGE / "contents" / "ui"
taskicon_path = PANEL_UI_DIR / "TaskIcon.qml"
taskicon = read(taskicon_path) if taskicon_path.is_file() else ""

S32_REQUIRED = [
    "panel/org.aerodock.panel/contents/ui/TaskIcon.qml",
    "tests/s3.2/README.md",
    "S3.2_REPORT.md",
]

for rel in S32_REQUIRED:
    check((ROOT / rel).is_file(), f"S3.2-01 required file: {rel}")

# S3.2-02: TaskIcon is a pure leaf component (plan § 10.3): SPDX header,
# plain Item root, verified imports only, balanced braces, no Plasmoid
# access (TD-010 boundary), no timers, and no model of its own — the
# model-role extraction stays in the host's delegate.
if taskicon:
    check("SPDX-License-Identifier" in taskicon,
          "S3.2-02 TaskIcon.qml has SPDX header")
    check(re.search(r"^Item\s*\{", taskicon, re.M) is not None,
          "S3.2-02 TaskIcon root is a plain Item (leaf component)")
    versioned32 = re.findall(r"^import org\.kde\.[\w.]+\s+\d+\.\d+",
                             taskicon, re.M)
    check(not versioned32, "S3.2-02 TaskIcon has no versioned org.kde.* imports",
          "; ".join(versioned32))
    check(taskicon.count("{") == taskicon.count("}"),
          "S3.2-02 TaskIcon.qml braces balanced",
          f"{taskicon.count('{')} vs {taskicon.count('}')}")
    check(re.search(r"\bPlasmoid\.\w+", taskicon) is None,
          "S3.2-02 TaskIcon has no Plasmoid access (TD-010 leaf boundary)")
    check(re.search(r"^\s*Timer\s*\{", taskicon, re.M) is None,
          "S3.2-02 TaskIcon has no Timer (event-driven only)")
    check("org.kde.taskmanager" not in taskicon
          and "TasksModel" not in taskicon,
          "S3.2-02 TaskIcon instantiates no model "
          "(extraction stays in the host delegate)")

# S3.2-03: icons come from the verified `decoration` role and are
# rendered by Kirigami.Icon (upstream Task.qml:571-580 — Kirigami.Icon
# consumes the resolved QIcon directly).
if taskicon and s3qml:
    check("Kirigami.Icon {" in taskicon,
          "S3.2-03 TaskIcon renders via Kirigami.Icon")
    check(re.search(r"source:\s*icon\.iconSource", taskicon) is not None,
          "S3.2-03 TaskIcon binds the icon source to its iconSource input")
    check(re.search(r"iconSource:\s*model\.decoration", s3qml) is not None,
          "S3.2-03 the host delegate feeds model.decoration into TaskIcon "
          "(no .desktop parsing, no theme lookups)")

# S3.2-04: indicators are bound to the verified Is*/ChildCount roles
# (enum keys == QML role names, abstracttasksmodel.cpp:20-31).
if s3qml:
    for role in ("model.IsLauncher", "model.IsWindow", "model.IsStartup",
                 "model.IsActive", "model.IsMinimized",
                 "model.IsDemandingAttention", "model.IsGroupParent",
                 "model.ChildCount", "model.AppName"):
        check(role in s3qml,
              f"S3.2-04 delegate extracts the verified role {role}")

if taskicon:
    check(re.search(r"visible:\s*icon\.isWindow\s*&&\s*!icon\.isLauncher",
                    taskicon) is not None,
          "S3.2-04 running dot on window/group rows only "
          "(isWindow && !isLauncher — plan § 10.3; group rows report "
          "isWindow via the first child)")
    check("Kirigami.Theme.highlightColor" in taskicon,
          "S3.2-04 active highlight uses the theme highlight color")
    check(re.search(r"opacity:\s*icon\.isMinimized\s*\?\s*0\.55\s*:\s*1\.0",
                    taskicon) is not None,
          "S3.2-04 minimized = restrained icon dimming (55 %)")
    check("Kirigami.Theme.neutralTextColor" in taskicon,
          "S3.2-04 attention indicator uses the theme attention color")
    check(re.search(r"visible:\s*icon\.isGroupParent", taskicon) is not None,
          "S3.2-04 group badge on group parents only")
    check(re.search(r"text:\s*icon\.childCount", taskicon) is not None,
          "S3.2-04 group badge shows the child count")

# S3.2-05: startup feedback is lazy — the busy animation object exists
# only in startup rows (plan § 10.3; upstream Task.qml:604-610; P1
# DockIcon pattern, proven on target).
if taskicon:
    check(re.search(r"Loader\s*\{", taskicon) is not None,
          "S3.2-05 TaskIcon uses a Loader for the startup state")
    check(re.search(r"active:\s*icon\.isStartup", taskicon) is not None,
          "S3.2-05 the startup Loader is active only while isStartup")

# S3.2-06: no out-of-scope interaction — the tiles were purely visual
# in S3.2; no handler may imply unimplemented features (launching,
# activation, menus, pin UI, reordering, DnD, previews).
#
# S3.3 AMENDMENT (2026-12-05): stage S3.3 deliberately added mouse
# interaction to the HOST DELEGATE (main.qml) — the two TapHandlers
# and the activation/new-instance request tokens there are now the
# S3.3 contract, pinned exactly by the new S3.3-03…S3.3-10 section
# below (which enforces a stricter, precise surface for main.qml than
# this blanket ban ever did: exactly two TapHandlers, an allow-list of
# three request methods, no excluded gestures). The rule here keeps
# holding — unchanged and unweakened — for every OTHER panel UI file:
# TaskIcon.qml remains the purely visual leaf of the S3.2 contract,
# and no UI file may imply features beyond S3.3.
#
# S3.4 AMENDMENT (2026-12-05): stage S3.4 then added the right-click
# context menu (contents/ui/TaskContextMenu.qml) — its menu items,
# launcher request calls and the launcherPosition/makeModelIndex
# reads are the S3.4 contract, pinned exactly by the new S3.4-02…
# S3.4-08 section below (which enforces a stricter, precise surface
# for the menu: exactly four items, exactly the two launcher request
# methods, action-time row re-resolution, no S3.5 tokens). The rule
# here keeps holding — unchanged and unweakened — for every remaining
# panel UI file: TaskIcon.qml stays the purely visual leaf.
for f in sorted(PANEL_UI_DIR.glob("*.qml")):
    if f.name == "main.qml":
        continue   # governed by S3.3-03…S3.3-10 since S3.3 (see above)
    if f.name == "TaskContextMenu.qml":
        continue   # governed by S3.4-02…S3.4-08 since S3.4 (see below)
    src32 = read(f)
    check(re.search(r"(TapHandler|HoverHandler|WheelHandler|MouseArea|MouseHandler)",
                    src32) is None,
          f"S3.2-06 no interaction handlers in {f.name} "
          "(leaf components stay visual)")
    check(re.search(r"onClicked|onPressed|onTapped|onWheel", src32) is None,
          f"S3.2-06 no click/press/wheel handlers in {f.name} "
          "(leaf components stay visual)")
    for token in ("requestActivate", "requestNewInstance",
                  "requestAddLauncher", "requestRemoveLauncher",
                  "makeModelIndex", "ContextMenu", "ToolTipArea"):
        check(token not in src32,
              f"S3.2-06 no '{token}' in {f.name} (later stage)")

# S3.2-07: the empty-state hint (plan § 10.5, TD-008) — visible only
# while the model is empty, so an empty dock stays discoverable and
# grab-able without widening a populated dock (invisible rows take no
# space in a Row).
if s3qml:
    # S4.1 amendment (2026-12-18): the S3.2 TEXT hint is superseded by
    # the S4.1 brief § 6 — the empty dock is a small TEXT-FREE capsule.
    # The S3.2 visibility binding moves into the preferred-length
    # ternary (count === 0 ? emptyLength : requestLength); the text is
    # gone BY DESIGN; the capsule contract is pinned by S4.1-05/S4.1-02.
    check("tasksModel.count === 0" in s3qml
          and "emptyLength" in s3qml,
          "S3.2-07 the empty state is bound to the model count "
          "(the S4.1 capsule ternary)")
    check("AeroDock is empty" not in s3qml,
          "S3.2-07 (S4.1) the empty state carries no text — the S4.1 "
          "capsule supersedes the S3.2 hint")

# S3.2-08: dynamic geometry with real icons — the S2 chain, untouched:
# a TaskIcon delegate sized by the adaptive tileEdge inside the plain
# centered Row; the placeholder delegate is gone; preferred length
# still follows dockRow.implicitWidth (S2-02/S3-10 re-run on the same
# file pin the rest of the chain).
if s3qml:
    check(re.search(r"delegate:\s*TaskIcon\s*\{", s3qml) is not None,
          "S3.2-08 the Repeater delegate is TaskIcon (real icons)")
    check("placeholderTile" not in s3qml,
          "S3.2-08 the S2 placeholder tile delegate is gone")
    check("placeholderMaxSize" not in s3qml,
          "S3.2-08 the tile cap constant was renamed to iconSize "
          "(plan § 14/S3.2) — no stale name left")
    # S4.1 amendment (2026-12-18): the delegate slot is the responsive
    # root.effTile (uniform for every element; derived from the adaptive
    # tileEdge — see S4.1-02/S4.1-05). The "adaptive sizing" intent is
    # unchanged and strengthened by the fit-to-screen dimension.
    check(re.search(r"width:\s*root\.effTile", s3qml) is not None
          and re.search(r"height:\s*root\.effTile", s3qml) is not None,
          "S3.2-08 the TaskIcon delegate keeps the adaptive sizing "
          "(S4.1: the responsive root.effTile)")
    check(re.search(r"^\s*ListView\s*\{", s3qml, re.M) is None,
          "S3.2-08 no ListView (plain Row + Repeater, plan § 5.1)")
    check(re.search(r"^\s*Row\s*\{", s3qml, re.M) is not None,
          "S3.2-08 the centered plain Row is preserved (S2 D3)")

# S3.2-09: no parallel application/icon list — the model stays the only
# source of task data (S3-08 pins the same rule for the pin list).
for src32 in (s3qml, taskicon):
    if src32:
        check(re.search(r"^\s*property\s+(var|list\s*<[^>]+>)\s+"
                        r"(apps|applications|icons|tasks|windows|launchers)\s*:",
                        src32, re.I | re.M) is None,
              "S3.2-09 no parallel JS array of applications/icons")

# S3.2-10: the runtime kit README carries the manual matrix (the
# S1/S2/S3.1 kit convention: statuses, safety, exact commands,
# rollback, rows mapped 1:1 to the stage brief's runtime checks).
s32_readme_path = ROOT / "tests" / "s3.2" / "README.md"
if s32_readme_path.is_file():
    r32 = read(s32_readme_path)
    for marker in ("R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8",
                   "R9", "R10", "R11", "R12", "NOT TESTED",
                   "USER CONFIRMATION", "kpackagetool6"):
        check(marker in r32, f"S3.2-10 tests/s3.2/README.md contains '{marker}'")

# S3.2-11: S3.2_REPORT.md carries the stage contract (the S1-08/S2-08/
# S3-12 pattern) and one of the four verdicts.
s32_report_path = ROOT / "S3.2_REPORT.md"
if s32_report_path.is_file():
    rep32 = read(s32_report_path)
    for marker in ("A. Summary", "B. Architecture", "C. Visual states",
                   "D. Geometry", "E. Files changed", "F. Tests",
                   "G. Performance", "H. Known limitations",
                   "I. Git status", "NOT TESTED", "USER CONFIRMATION"):
        check(marker in rep32, f"S3.2-11 S3.2_REPORT.md contains '{marker}'")
    check(re.search(r"S3\.2 (PASSED|PASSED WITH MINOR ISSUES|BLOCKED|FAILED)",
                    rep32) is not None,
          "S3.2-11 S3.2_REPORT.md states one of the four verdicts")

# ---------------------------------------------------------------- S3.3 (launching & window interaction)
# Structural contract of stage S3.3: functional mouse interaction on
# the S3.2 delegate (S3.3 brief § 5–§ 9; plan § 9.3, § 14/S3.3). The
# host delegate in main.qml owns exactly two TapHandlers — left =
# activate/launch dispatcher, middle = new instance — and forwards
# its CURRENT row plus live model data to the ported upstream
# dispatcher in contents/code/TaskTools.js, which derives every model
# index at click time through the verified tasksModel.makeModelIndex()
# and drives only the single TasksModel's native request methods
# (requestActivate, requestNewInstance, requestToggleMinimized —
# tasksmodel.h:765/773/819, all Q_INVOKABLE). TaskIcon.qml stays the
# byte-unchanged visual leaf (S3.2); no menus (S3.4), no wheel, no
# drag-and-drop, no reordering, no second model, no timers.
tasktools_path = PANEL_PACKAGE / "contents" / "code" / "TaskTools.js"
tasktools = read(tasktools_path) if tasktools_path.is_file() else ""

S33_REQUIRED = [
    "panel/org.aerodock.panel/contents/code/TaskTools.js",
    "tests/s3.3/README.md",
    "S3.3_REPORT.md",
]
for rel in S33_REQUIRED:
    check((ROOT / rel).is_file(), f"S3.3-01 required file: {rel}")

# S3.3-02: TaskTools.js is the ported upstream subset — a .pragma
# library (no ids, collaborators passed in), the verified taskmanager
# import (role enum values for the data() invocable), balanced braces,
# and NONE of the deliberately-unported upstream features (wheel
# cycling, group popups/dialogs, tooltip plumbing, delegate-geometry
# publishing, timers).
if tasktools:
    check("SPDX-License-Identifier" in tasktools,
          "S3.3-02 TaskTools.js has SPDX header")
    check(".pragma library" in tasktools,
          "S3.3-02 TaskTools.js is a .pragma library (stateless JS)")
    check(".import org.kde.taskmanager as TaskManager" in tasktools,
          "S3.3-02 TaskTools.js imports the taskmanager namespace (role enums)")
    check(tasktools.count("{") == tasktools.count("}"),
          "S3.3-02 TaskTools.js braces balanced",
          f"{tasktools.count('{')} vs {tasktools.count('}')}")
    for token in ("activateNextPrevTask", "createGroupDialog",
                  "showToolTip", "requestPublishDelegateGeometry",
                  "Timer", "setInterval"):
        check(token not in tasktools,
              f"S3.3-02 TaskTools.js does not port '{token}' (out of S3.3 scope)")


def qml_blocks(src: str, opener: str) -> list[str]:
    """Brace-balanced blocks for each `opener {` occurrence (comment
    mentions of the opener without a following brace are skipped)."""
    blocks = []
    pos = 0
    pat = re.compile(re.escape(opener) + r"\s*\{")
    while True:
        m = pat.search(src, pos)
        if not m:
            return blocks
        i = m.end() - 1  # position of the "{" the pattern ended on
        depth = 0
        for j in range(i, len(src)):
            if src[j] == "{":
                depth += 1
            elif src[j] == "}":
                depth -= 1
                if depth == 0:
                    blocks.append(src[i:j + 1])
                    pos = j + 1
                    break
        else:
            return blocks


# S3.3-03: the interaction surface of the host delegate — exactly the
# upstream TapHandler form (plasma-desktop Task.qml:420-449): one
# left-button handler forwarding to TaskTools.activateTask, one
# middle-button handler forwarding to TaskTools.requestNewInstance,
# the TaskTools.js import, the delegate id and the live row
# (`required property int index`) the handlers read at click time.
#
# S3.4 AMENDMENT (2026-12-05): stage S3.4 added a THIRD TapHandler to
# the same delegate — the right-button context-menu opener. The
# S3.3 left/middle contract below is UNCHANGED and unweakened (same
# count expectation lifted from two to three only because the S3.4
# handler joins the pair; the left/middle dispatch assertions are
# byte-identical to before). The right handler's exact surface is
# pinned — stricter — by S3.4-03 below (right button only, opens the
# menu, never an activation, never present in the left/middle
# handlers).
if s3qml:
    check(re.search(r'import\s+"\.\./code/TaskTools\.js"\s+as\s+TaskTools',
                    s3qml) is not None,
          "S3.3-03 main.qml imports the ported TaskTools dispatcher")
    check("required property int index" in s3qml,
          "S3.3-03 the delegate exposes its live row (required property int index)")
    check(re.search(r"id:\s*taskDelegate", s3qml) is not None,
          "S3.3-03 the delegate carries the id the handlers read from")
    handlers33 = qml_blocks(s3qml, "TapHandler")
    check(len(handlers33) == 3,
          "S3.3-03 exactly three TapHandlers in the delegate "
          "(left + middle + the S3.4 right-button menu opener)",
          f"found {len(handlers33)}")
    if len(handlers33) == 3:
        left33, middle33 = handlers33[0], handlers33[1]
        check("Qt.LeftButton" in left33
              and "TaskTools.activateTask(" in left33,
              "S3.3-03 the left TapHandler dispatches TaskTools.activateTask")
        check("TaskTools.requestNewInstance(" not in left33,
              "S3.3-03 the left TapHandler never requests a new instance "
              "(Shift is routed inside the dispatcher, with an early return)")
        check("Qt.MiddleButton" in middle33
              and "TaskTools.requestNewInstance(" in middle33,
              "S3.3-03 the middle TapHandler dispatches TaskTools.requestNewInstance")
        check("TaskTools.activateTask(" not in middle33,
              "S3.3-03 the middle TapHandler never runs the activation path")
        check("Qt.RightButton" not in left33 and "Qt.RightButton" not in middle33,
              "S3.3-03 the S3.3 handlers stay button-separated "
              "(no right-button handling outside the S3.4 handler)")

# S3.3-04: the click-time index rule (brief § 5.1) — every model index
# is derived at interaction time inside the dispatcher through the
# verified tasksModel.makeModelIndex(row[, childRow]) (tasksmodel.h:994,
# Q_INVOKABLE); nothing caches a QModelIndex or stores a row for
# later use anywhere in the panel UI or the dispatcher.
if tasktools:
    check("tasksModel.makeModelIndex(row)" in tasktools,
          "S3.3-04 top-level indexes come from makeModelIndex(row) at click time")
    check("makeModelIndex(row, i)" in tasktools,
          "S3.3-04 grouped children come from makeModelIndex(row, childRow)")
    check("tasksModel.rowCount(parentIndex)" in tasktools,
          "S3.3-04 the group branch enumerates children through the "
          "invokable rowCount (tasksmodel.h:114)")
for f in sorted(PANEL_UI_DIR.glob("*.qml")) + [tasktools_path]:
    if not f.is_file():
        continue
    src = read(f)
    check(re.search(r"QPersistentModelIndex|makePersistentModelIndex", src) is None,
          f"S3.3-04 no persistent/cached model index in {f.name}")
    check(re.search(r"property\s+\S+\s+"
                    r"(modelIndex|currentIndex|cachedIndex|storedIndex|lastIndex)\s*:",
                    src) is None,
          f"S3.3-04 no cached index property in {f.name} "
          "(live delegate data only)")

# S3.3-05: only verified native request methods drive the model
# (tasksmodel.h:765/773/819 — all Q_INVOKABLE, all used by the
# upstream TaskTools.js), and the group roles are read through the
# data() invocable with the taskmanager role enums (exactly how the
# upstream dispatcher reads child state).
#
# S3.5 AMENDMENT (2026-12-05): stage S3.5 added the context-menu window
# actions to the same dispatcher (TaskTools.js closeWindow /
# closeAllWindows), whose native call is TasksModel::requestClose
# (tasksmodel.h:789, Q_INVOKABLE; verified source semantics: a normal
# close request — never a forced termination). The dispatcher therefore
# now drives exactly FOUR native request methods; the exact S3.5
# dispatcher surface is pinned stricter by S3.5-09 below (context
# helpers, action-time resolvers, and the rule that launcher management
# stays out of the dispatcher).
requests33 = set(re.findall(r"tasksModel\.(request\w+)\(", tasktools)) \
    | set(re.findall(r"tasksModel\.(request\w+)\(", s3qml))
check(requests33 == {"requestActivate", "requestNewInstance",
                      "requestToggleMinimized", "requestClose"},
      "S3.3-05 the interaction drives exactly requestActivate / "
      "requestNewInstance / requestToggleMinimized / requestClose",
      str(sorted(requests33)))
for role in ("IsActive", "LastActivated", "StackingOrder"):
    check(f"TaskManager.AbstractTasksModel.{role}" in tasktools,
          f"S3.3-05 the dispatcher reads the verified role {role} "
          "through the data() invocable")

# S3.3-06: gesture separation — middle click has its own handler, and
# Shift+left click is detected from the click modifiers inside the
# dispatcher with an early return, so one gesture can never run both
# the new-instance and the activation path (upstream TaskTools.js:
# 120-123).
if tasktools:
    check(re.search(r"modifiers\s*&\s*Qt\.ShiftModifier\)\s*\{\s*"
                    r"requestNewInstance\(row, tasksModel\);\s*return;",
                    tasktools) is not None,
          "S3.3-06 Shift + left click routes to the new-instance request "
          "and returns early (never also an activation)")

# S3.3-07: the verified per-row semantics (plan § 9.3, ported from the
# verified TaskTools.js): startup = no duplicate launch; group = cycle
# with wrap / most-recently-used child; minimized = restore + activate;
# active = minimize; everything else = activate (which launches a
# pinned launcher natively).
if tasktools:
    check(re.search(r"model\.IsStartup\)\s*\{\s*return;", tasktools) is not None,
          "S3.3-07 startup rows are a no-op (no duplicate launch while starting)")
    check(re.search(r"model\.IsGroupParent\)\s*\{", tasktools) is not None,
          "S3.3-07 grouped rows take the group branch (a group is never "
          "treated as an ordinary launcher)")
    check("childTaskList[nextTask]" in tasktools
          and "nextTask >= childTaskList.length" in tasktools,
          "S3.3-07 a group with an active child cycles to the next child (wrap)")
    check("TaskManager.AbstractTasksModel.LastActivated" in tasktools
          and "TaskManager.AbstractTasksModel.StackingOrder" in tasktools,
          "S3.3-07 a group without an active child activates the most "
          "recently used child (LastActivated, StackingOrder fallback)")
    check(re.search(r"model\.IsMinimized\)\s*\{\s*"
                    r"tasksModel\.requestToggleMinimized\(index\);\s*"
                    r"tasksModel\.requestActivate\(index\);\s*return;",
                    tasktools) is not None,
          "S3.3-07 a minimized window is restored (toggle) and then activated")
    check(re.search(r"model\.IsActive\)\s*\{\s*"
                    r"tasksModel\.requestToggleMinimized\(index\);\s*return;",
                    tasktools) is not None,
          "S3.3-07 clicking the already-active window minimizes it")
    check(re.search(r"requestToggleMinimized\(index\);\s*return;\s*\}[\s\S]*?"
                    r"tasksModel\.requestActivate\(index\);",
                    tasktools) is not None,
          "S3.3-07 every other row falls through to a plain activation "
          "(raises an inactive window; launches a pinned launcher)")
    check("tasksModel.requestNewInstance(tasksModel.makeModelIndex(row));"
          in tasktools,
          "S3.3-07 the new-instance request resolves its index at click time")

# S3.3-08: nothing beyond the S3.3 gesture surface in ANY panel file —
# no right-click menu, no wheel, no drag-and-drop, no reordering, no
# window close, no pin/unpin, no further window-state requests (these
# belong to S3.4+ or are excluded by the brief § 6.6/§ 9).
#
# S3.4 AMENDMENT (2026-12-05): the S3.4 scope legitimately added the
# right-click context menu — `Qt.RightButton`, the ContextMenu tokens,
# the launcher request methods and the move/syncLaunchers calls now
# live in exactly two files: main.qml (the right TapHandler + the lazy
# menu opener) and TaskContextMenu.qml (the menu itself). Both are
# governed — stricter — by the new S3.4-03…S3.4-08 section (right
# button only in the menu opener, exactly two launcher request
# methods in the menu, no S3.5 tokens anywhere). This ban keeps
# holding — unchanged and unweakened — for every OTHER panel UI file
# (TaskIcon.qml) and the TaskTools dispatcher.
#
# S3.5 AMENDMENT (2026-12-05): the S3.5 scope legitimately added the
# context-menu window actions to the TaskTools dispatcher — the
# `requestClose` native call now lives there (exactly how S3.4 put the
# launcher calls in the menu: the interaction code drives the model's
# native requests). The dispatcher's exact surface is now pinned
# — stricter — by S3.3-02/S3.3-04/S3.3-05 (the amended request
# allow-list) and the new S3.5-06…S3.5-09 section below (the window
# helpers' form, the action-time index rule, and the rule that
# launcher management stays OUT of the dispatcher). This ban keeps
# holding — unchanged and unweakened — for every other panel UI file
# (TaskIcon.qml).
S34_GOVERNED_FILES = {"main.qml", "TaskContextMenu.qml", "TaskTools.js"}
for f in sorted(PANEL_UI_DIR.glob("*.qml")) + [tasktools_path]:
    if not f.is_file():
        continue
    if f.name in S34_GOVERNED_FILES:
        continue   # governed by S3.4-03…S3.4-08 since S3.4 (see above)
    src = read(f)
    for token in ("Qt.RightButton", "onWheel", "WheelHandler",
                  "DragHandler", "HoverHandler", "MouseArea",
                  "MouseHandler", "ContextMenu", "ToolTipArea",
                  "requestClose", "requestAddLauncher",
                  "requestRemoveLauncher", "requestToggleMaximized",
                  "requestVirtualDesktops", "requestToggleGrouping",
                  "syncLaunchers", "tasksModel.move("):
        check(token not in src,
              f"S3.3-08 no '{token}' in {f.name} (outside the S3.3 scope)")

# S3.3-09: the runtime kit README carries the manual matrix (the
# S1/S2/S3.1/S3.2 kit convention: statuses, safety, exact commands,
# rollback, rows mapped 1:1 to the stage brief's runtime checks).
s33_readme_path = ROOT / "tests" / "s3.3" / "README.md"
if s33_readme_path.is_file():
    r33 = read(s33_readme_path)
    for marker in ("R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8",
                   "R9", "R10", "R11", "R12", "R13", "R14", "R15",
                   "NOT TESTED", "USER CONFIRMATION", "kpackagetool6"):
        check(marker in r33, f"S3.3-09 tests/s3.3/README.md contains '{marker}'")

# S3.3-10: S3.3_REPORT.md carries the stage contract (A–H per the
# stage brief, plus the performance discipline section) and one of
# the four verdicts.
s33_report_path = ROOT / "S3.3_REPORT.md"
if s33_report_path.is_file():
    rep33 = read(s33_report_path)
    for marker in ("A. Summary", "B. Interaction behavior", "C. API usage",
                   "D. Index handling", "E. Files changed", "F. Tests",
                   "G. Known limitations", "H. Git status",
                   "NOT TESTED", "USER CONFIRMATION"):
        check(marker in rep33, f"S3.3-10 S3.3_REPORT.md contains '{marker}'")
    check(re.search(r"S3\.3 (PASSED|PASSED WITH MINOR ISSUES|BLOCKED|FAILED)",
                    rep33) is not None,
          "S3.3-10 S3.3_REPORT.md states one of the four verdicts")

# ---------------------------------------------------------------- S3.4 (context menu, pinning & reordering)
# Structural contract of stage S3.4: the first functional right-click
# context menu and launcher management (S3.4 brief § 5–§ 8; plan
# § S3.4). A third, button-separated TapHandler on the host delegate
# opens a lazily created menu (one Component + createObject per click,
# destroy-on-Closed); the menu identifies applications ONLY through
# their launcher URLs plus the model's native matcher
# (TasksModel::launcherPosition — tasksmodel.h:756) and drives exactly
# the verified native launcher methods: requestAddLauncher with the
# WITH-icon LauncherUrl (tasksmodel.h:694), requestRemoveLauncher with
# LauncherUrlWithoutIcon (tasksmodel.h:707), move() + syncLaunchers()
# for reordering (tasksmodel.h:972/981) — with rows re-resolved at
# ACTION time and movement boundaries checked on both sides. The S3.1
# sync persists every change; no second representation of the list,
# no timers, no polling, no S3.5 functionality (no per-window entries,
# no close, no group popups).
taskmenu_path = PANEL_UI_DIR / "TaskContextMenu.qml"
taskmenu = read(taskmenu_path) if taskmenu_path.is_file() else ""

S34_REQUIRED = [
    "panel/org.aerodock.panel/contents/ui/TaskContextMenu.qml",
    "tests/s3.4/README.md",
    "S3.4_REPORT.md",
]
for rel in S34_REQUIRED:
    check((ROOT / rel).is_file(), f"S3.4-01 required file: {rel}")

# S3.4-02: the menu component's form — the on-target-proven P1 menu
# lifecycle ported to the panel package: PlasmaExtras.Menu root, the
# destroy-on-Closed lifecycle (NO "closed" signal — the P1 on-target
# regression, re-enforced here for the new file), the role-enum
# taskmanager import with NO model instantiation, no Plasmoid access
# (TD-010), no timers, balanced braces.
if taskmenu:
    check("SPDX-License-Identifier" in taskmenu,
          "S3.4-02 TaskContextMenu.qml has SPDX header")
    check(re.search(r"^PlasmaExtras\.Menu\s*\{", taskmenu, re.M) is not None,
          "S3.4-02 TaskContextMenu root is PlasmaExtras.Menu")
    versioned34 = re.findall(r"^import org\.kde\.[\w.]+\s+\d+\.\d+",
                             taskmenu, re.M)
    check(not versioned34, "S3.4-02 TaskContextMenu has no versioned org.kde.* imports",
          "; ".join(versioned34))
    check("import org.kde.plasma.extras as PlasmaExtras" in taskmenu
          and "import org.kde.plasma.core as PlasmaCore" in taskmenu
          and "import org.kde.taskmanager as TaskManager" in taskmenu,
          "S3.4-02 TaskContextMenu imports the verified menu/task surface")
    check(taskmenu.count("{") == taskmenu.count("}"),
          "S3.4-02 TaskContextMenu.qml braces balanced",
          f"{taskmenu.count('{')} vs {taskmenu.count('}')}")
    check("onStatusChanged" in taskmenu
          and "PlasmaExtras.Menu.Closed" in taskmenu
          and "menu.destroy()" in taskmenu,
          "S3.4-02 the menu destroys itself on Status.Closed "
          "(the P1/upstream lifecycle)")
    check("onClosed" not in taskmenu,
          "S3.4-02 the menu avoids the non-existent closed signal "
          "(P1 on-target regression guard)")
    check(re.search(r"TasksModel\s*\{", taskmenu) is None,
          "S3.4-02 TaskContextMenu instantiates no model "
          "(role enums only — the single-TasksModel rule)")
    check(re.search(r"\bPlasmoid\.\w+", taskmenu) is None,
          "S3.4-02 TaskContextMenu has no Plasmoid access (TD-010 boundary)")
    check(re.search(r"^\s*Timer\s*\{", taskmenu, re.M) is None,
          "S3.4-02 TaskContextMenu has no Timer (event-driven only)")
    check("TaskManager.AbstractTasksModel" in taskmenu,
          "S3.4-02 the menu reads role enums through the namespace "
          "(the same import TaskTools.js uses)")

# S3.4-03: the right-click wiring in the host — a third TapHandler,
# button-separated from the S3.3 pair, dispatching ONLY the lazy menu
# opener; the opener gates startup rows and URL-less rows; exactly one
# menu Component whose instantiation is the only TaskContextMenu use.
if s3qml:
    handlers34 = qml_blocks(s3qml, "TapHandler")
    right34 = [h for h in handlers34 if "Qt.RightButton" in h]
    check(len(right34) == 1,
          "S3.4-03 exactly one right-button TapHandler in the delegate",
          f"found {len(right34)}")
    if len(right34) == 1:
        check("root.openTaskContextMenu(taskDelegate," in right34[0],
              "S3.4-03 the right TapHandler opens only the context menu")
        check("TaskTools.activateTask(" not in right34[0]
              and "TaskTools.requestNewInstance(" not in right34[0],
              "S3.4-03 right-click never triggers the S3.3 activation/"
              "new-instance paths (button separation)")
    check(re.search(r"function openTaskContextMenu\(", s3qml) is not None,
          "S3.4-03 the host owns the menu opener (openTaskContextMenu)")
    check("if (model.IsStartup) {" in s3qml,
          "S3.4-03 the opener no-ops on startup rows (the S3.3 convention)")
    check("urlWithoutIcon.toString() === \"\"" in s3qml,
          "S3.4-03 the opener no-ops on rows without a launcher URL "
          "(no empty menu)")
    components34 = qml_blocks(s3qml, "Component")
    check(len(components34) == 1,
          "S3.4-03 exactly one menu Component in the host "
          "(no permanently instantiated menu)",
          f"found {len(components34)}")
    if len(components34) == 1:
        check("TaskContextMenu" in components34[0],
              "S3.4-03 the Component wraps TaskContextMenu")
    check("createObject(delegateItem" in s3qml
          and ".openRelative()" in s3qml,
          "S3.4-03 the menu is created by the host via createObject and "
          "opened relative to the clicked tile")

# S3.4-04: the lazy lifecycle end-to-end — the menu type is referenced
# ONLY inside the menu Component (no delegate ever holds a menu), and
# the destroy-on-Closed guarantee keeps repeated open/close cycles from
# accumulating objects.
if s3qml and taskmenu:
    check(s3qml.count("TaskContextMenu {") == 1,
          "S3.4-04 TaskContextMenu is instantiated only inside the menu "
          "Component (lazy, one per right-click)")
    check("createObject" in s3qml,
          "S3.4-04 the menu is created lazily through Component.createObject()")

# S3.4-05: launcher identification — URLs and the model's own matcher
# only, never names or icon names; the identity is captured at
# menu-open time and re-resolved at action time.
if taskmenu:
    check("required property var launcherUrl" in taskmenu
          and "required property var launcherUrlWithoutIcon" in taskmenu,
          "S3.4-05 the menu receives the row's launcher URLs as identity "
          "inputs (captured from live model data at open time)")
    check(taskmenu.count("launcherPosition(launcherUrlWithoutIcon)") >= 2,
          "S3.4-05 pinned-ness is decided by launcherPosition() — the "
          "model's own URL matcher — for visibility AND at action time")
    check("visible: !menu.pinned" in taskmenu
          and "visible: menu.pinned" in taskmenu,
          "S3.4-05 item visibility derives from the native pinned state "
          "(no name/icon-name identification)")
    for token in ("AppName", "model.display", "decoration"):
        check(token not in taskmenu,
              f"S3.4-05 no identification through '{token}' "
              "(names are not identity)")

# S3.4-06: pin/unpin use the correct URLs and exactly the two verified
# launcher request methods — nothing else drives the model from the
# menu; pin and unpin are mutually exclusive on the same pinned state.
#
# S3.5 NOTE (2026-12-05): this check stays UNCHANGED and still exact —
# the S3.5 window actions deliberately add NO model request call to
# the menu file: they flow through the ported dispatcher (TaskTools.js
# activateWindow / closeWindow / closeAllWindows), exactly like the
# S3.3 click semantics flow through TaskTools.activateTask. The
# dispatcher's own four-method allow-list is S3.3-05 (amended); its
# window-helper contract is S3.5-09 below.
if taskmenu:
    check("tasksModel.requestAddLauncher(menu.launcherUrl)" in taskmenu,
          "S3.4-06 pin uses requestAddLauncher with the WITH-icon "
          "LauncherUrl (the icon query is deliberately preserved)")
    check("tasksModel.requestRemoveLauncher(menu.launcherUrlWithoutIcon)"
          in taskmenu,
          "S3.4-06 unpin uses requestRemoveLauncher with "
          "LauncherUrlWithoutIcon (identity only, the speed-optimization "
          "role)")
    requests34 = set(re.findall(r"tasksModel\.(request\w+)\(", taskmenu))
    check(requests34 == {"requestAddLauncher", "requestRemoveLauncher"},
          "S3.4-06 the menu drives exactly requestAddLauncher / "
          "requestRemoveLauncher",
          str(sorted(requests34)))
    pin_block34 = next((b for b in qml_blocks(taskmenu, "PlasmaExtras.MenuItem")
                        if "Pin to Dock" in b), "")
    unpin_block34 = next((b for b in qml_blocks(taskmenu, "PlasmaExtras.MenuItem")
                          if "Remove from Dock" in b), "")
    check("visible: !menu.pinned" in pin_block34
          and "visible: menu.pinned" in unpin_block34,
          "S3.4-06 pin and unpin are never offered for the same item")

# S3.4-07: the reorder — move() + syncLaunchers() as a pair, movement
# boundaries checked client-side AND visibility-gated to pinned
# launchers that can actually move; every row is re-resolved at ACTION
# time (the menu may outlive model changes); no stored rows or indexes.
if taskmenu:
    check("tasksModel.move(row, newPos);" in taskmenu
          and "tasksModel.syncLaunchers();" in taskmenu,
          "S3.4-07 reordering is move() followed by syncLaunchers()")
    check("newPos < 0 || newPos >= tasksModel.count" in taskmenu,
          "S3.4-07 movement boundaries are checked before the move")
    check("launcherPosition(neighborUrl) === -1" in taskmenu,
          "S3.4-07 the destination must itself be a pinned launcher slot "
          "(reordering stays inside the pinned section)")
    check("visible: menu.pinned && menu.launcherPos > 0" in taskmenu,
          "S3.4-07 'Move earlier' requires pinned AND not-first "
          "(an unpinned row reports launcherPos -1 and must never move)")
    check("visible: menu.pinned && menu.launcherPos < menu.pinnedCount - 1"
          in taskmenu,
          "S3.4-07 'Move later' requires pinned AND not-last (the raw "
          "comparison alone would be true for the -1 of unpinned rows)")
    check("tasksModel.launcherList.length" in taskmenu,
          "S3.4-07 the pinned-section size derives from launcherList "
          "(one entry per pinned launcher, running or not)")
    check("makeModelIndex(i)" in taskmenu
          and "makeModelIndex(newPos)" in taskmenu,
          "S3.4-07 rows are re-resolved at action time through "
          "makeModelIndex (no stored rows)")
    makeModelIndexNoChild = re.search(r"makeModelIndex\([^)]*,", taskmenu)
    check(makeModelIndexNoChild is None,
          "S3.4-07 no child-row enumeration in the menu (grouped-window "
          "lists are S3.5)")
    # S3.5 NOTE (2026-12-05): this per-FILE ban stays UNCHANGED and
    # still holds — the S3.5 grouped-window list deliberately does not
    # enumerate inside the menu file: the host builds the plain window
    # snapshot through the dispatcher's contextWindowList (enumeration
    # lives in TaskTools.js, where the S3.3 group code already
    # enumerates children), and the menu renders that snapshot. The
    # menu-side S3.5 contract is S3.5-02…S3.5-08 below.
    check(re.search(r"launcherPosition\(launcherUrlWithoutIcon\);\s*\n"
                    r"\s*if \(pos === -1\)", taskmenu) is not None,
          "S3.4-07 the action-time re-read aborts safely if the app was "
          "unpinned while the menu was open")

# S3.4-08: nothing beyond the S3.4 scope — no S3.5 functionality
# (per-window entries, close, child-window menus), no excluded gestures,
# no timers — in the menu or the host.
#
# S3.5 NOTE (2026-12-05): these per-FILE bans stay UNCHANGED and still
# hold — the S3.5 window functionality deliberately lives OUTSIDE these
# two files' token surfaces: the window actions run through the
# dispatcher (TaskTools.js, governed by the amended S3.3-05 and the new
# S3.5-06…S3.5-09) and the per-window data arrives as the plain
# windowSnapshot built by the host (governed by S3.5-02/S3.5-08). The
# menu keeps exactly its S3.4 launcher tokens plus the TaskTools
# delegation pinned below.
menu_bans34 = ("requestActivate", "requestNewInstance",
               "requestToggleMinimized", "requestClose",
               "requestToggleMaximized", "requestVirtualDesktops",
               "requestToggleGrouping", "requestPublishDelegateGeometry",
               "WheelHandler", "DragHandler", "HoverHandler", "MouseArea",
               "MouseHandler", "ToolTipArea", "ChildCount", "childRow",
               "rowCount(", "Timer", "New Window", "DelegateModel")
for token in menu_bans34:
    check(token not in taskmenu,
          f"S3.4-08 no '{token}' in TaskContextMenu.qml (outside the "
          "S3.4 menu scope)")
host_bans34 = ("onWheel", "WheelHandler", "DragHandler", "HoverHandler",
               "MouseArea", "MouseHandler", "ToolTipArea", "requestClose",
               "requestToggleMaximized", "requestVirtualDesktops",
               "requestToggleGrouping", "requestAddLauncher(",
               "requestRemoveLauncher(", "syncLaunchers(", "tasksModel.move(")
for token in host_bans34:
    check(token not in s3qml,
          f"S3.4-08 no '{token}' in main.qml (the launcher operations live "
          "in the menu component; nothing beyond the S3.4 surface)")

# S3.4-09: persistence is reused, never duplicated — the S3.1 sync stays
# the ONLY writer, and neither file adds a second representation of the
# launcher list, a config key, or a manual config write.
if taskmenu:
    check("pinnedLaunchers" not in taskmenu
          and "writeConfig" not in taskmenu,
          "S3.4-09 the menu writes no configuration (persistence flows "
          "only through launcherList → the S3.1 sync)")
    check("launcherList =" not in taskmenu,
          "S3.4-09 the menu never assigns launcherList (reads only)")
if s3qml:
    check(s3qml.count("onLauncherListChanged") == 1
          and s3qml.count("function onPinnedLaunchersChanged()") == 1,
          "S3.4-09 exactly the two pre-existing S3.1 sync handlers "
          "(no duplicate synchronization)")

# S3.4-10: the runtime kit README carries the manual matrix (the
# S1/S2/S3.1/S3.2/S3.3 kit convention: statuses, safety, exact commands,
# rollback, rows mapped 1:1 to the stage brief's runtime checks).
s34_readme_path = ROOT / "tests" / "s3.4" / "README.md"
if s34_readme_path.is_file():
    r34 = read(s34_readme_path)
    for marker in ("R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8",
                   "R9", "R10", "R11", "R12", "R13", "R14", "R15",
                   "R16", "R17", "R18",
                   "NOT TESTED", "USER CONFIRMATION", "kpackagetool6",
                   "s3.1-seed-pinned.sh", "s3.1-verify-pinned.sh"):
        check(marker in r34, f"S3.4-10 tests/s3.4/README.md contains '{marker}'")

# S3.4-11: S3.4_REPORT.md carries the stage contract (A–I per the S3.4
# brief § 12), the verified-API citations for every used TasksModel
# method, and one of the four verdicts.
s34_report_path = ROOT / "S3.4_REPORT.md"
if s34_report_path.is_file():
    rep34 = read(s34_report_path)
    for marker in ("A. Summary", "B. Menu behavior",
                   "C. Pinning and unpinning", "D. Reordering",
                   "E. Persistence", "F. Files changed", "G. Tests",
                   "H. Known limitations", "I. Git status",
                   "NOT TESTED", "USER CONFIRMATION", "launcherPosition"):
        check(marker in rep34, f"S3.4-11 S3.4_REPORT.md contains '{marker}'")
    for cite in ("tasksmodel.h:694", "tasksmodel.h:707", "tasksmodel.h:756",
                 "tasksmodel.h:972", "tasksmodel.h:981"):
        check(cite in rep34,
              f"S3.4-11 S3.4_REPORT.md cites the verified API '{cite}'")
    check(re.search(r"S3\.4 (PASSED|PASSED WITH MINOR ISSUES|BLOCKED|FAILED)",
                    rep34) is not None,
          "S3.4-11 S3.4_REPORT.md states one of the four verdicts")

# ---------------------------------------------------------------- S3.5 (grouped windows & window-list menu)
# Structural contract of stage S3.5 (brief S3.5 § 5–§ 11): the S3.4
# context menu grows window management — Activate Window / Close
# Window for a single running window, a per-window section for grouped
# applications, and Close All Windows behind a confirmation submenu.
# Architecture (the plan's S3.5 section): the HOST captures a plain
# window snapshot at open time (the dispatcher enumerates group
# children through makeModelIndex(row, childRow) — tasksmodel.h:994 —
# and reads each window's transient id / title / state through the
# data() invocable); the MENU renders that snapshot and delegates
# every action to the dispatcher helpers, which re-resolve the CURRENT
# row at click time by the transient window id (never a cached row or
# QModelIndex, never a persisted id — brief § 7). Closing is the native
# TasksModel::requestClose (tasksmodel.h:789; the Wayland model issues
# a normal window close, never a forced termination), and Close All
# rides the grouping proxy's native group-close semantics (one
# requestClose on the group-parent row). A model guard closes the menu
# on every structural model change. No second model, no proxy of our
# own, no timers, no popup windows, no previews, no drag/wheel/audio.
S35_REQUIRED = [
    "tests/s3.5/README.md",
    "S3.5_REPORT.md",
]
for rel in S35_REQUIRED:
    check((ROOT / rel).is_file(), f"S3.5-01 required file: {rel}")

# S3.5-02: the menu receives the plain window snapshot and derives its
# window-section state from it — never from a row, an index, a name or
# an icon; the single-window items are gated to exactly one window of a
# non-grouped row (a launcher with no running window gets NO window
# action at all).
if taskmenu:
    check("required property var windowSnapshot" in taskmenu,
          "S3.5-02 the menu receives the open-time window snapshot as a "
          "required input (plain data: transient ids, titles, flags)")
    check("readonly property int windowCount: windows.length" in taskmenu,
          "S3.5-02 the menu derives the window count from the snapshot")
    check("readonly property bool isGroup: windowSnapshot" in taskmenu,
          "S3.5-02 the group gate reads the snapshot's verified "
          "isGroupParent flag (never a title/name heuristic)")
    check("visible: menu.singleWindow" in taskmenu,
          "S3.5-02 the single-window items are visible only for exactly "
          "one window of a non-grouped row")
    check('i18n("Activate Window")' in taskmenu
          and 'i18n("Close Window")' in taskmenu,
          "S3.5-02 the two single-window actions exist (brief § 5 minimum)")
    check("enabled: menu.singleWindow && menu.windowSnapshot.isClosable"
          " === true" in taskmenu,
          "S3.5-02 Close Window respects the model's closability flag "
          "(offered only when the window can be closed)")

# S3.5-03: the single-window actions delegate to the dispatcher with
# the window's transient id (the menu never resolves an index of its
# own; the re-resolution at click time lives in TaskTools.js — § 06).
if taskmenu:
    check("TaskTools.activateWindow(menu.windows[0].winId," in taskmenu,
          "S3.5-03 Activate Window passes the window id to the dispatcher")
    check("TaskTools.closeWindow(menu.windows[0].winId," in taskmenu,
          "S3.5-03 Close Window passes the window id to the dispatcher")
    check('import "../code/TaskTools.js" as TaskTools' in taskmenu,
          "S3.5-03 the menu delegates window actions through the ported "
          "dispatcher (the same import the host uses)")

# S3.5-04: the dynamic grouped-window section — built once at open time
# with the verified upstream mechanics (Qt.createQmlObject a MenuItem
# parented to the menu, position it with addMenuItem(item, before)),
# anchored before the group-level Close All item, with a section header,
# per-window Activate/Close pairs, distinguishing labels and per-child
# closability gating.
if taskmenu:
    check("function buildWindowSection(): void {" in taskmenu,
          "S3.5-04 the menu builds its window section in one function")
    check("Component.onCompleted: {\n        buildWindowSection();" in taskmenu,
          "S3.5-04 the section is built once at menu-open time (before "
          "openRelative builds the native menu)")
    check("Qt.createQmlObject(`" in taskmenu
          and "PlasmaExtras.MenuItem {}" in taskmenu,
          "S3.5-04 dynamic entries use the verified upstream "
          "Qt.createQmlObject MenuItem form")
    check("menu.addMenuItem(header, closeAllItem)" in taskmenu
          and "menu.addMenuItem(activateEntry, closeAllItem)" in taskmenu
          and "menu.addMenuItem(closeEntry, closeAllItem)" in taskmenu,
          "S3.5-04 dynamic entries are positioned with the verified "
          "addMenuItem(item, before) invocable (anchored before the "
          "group-level item)")
    check("header.section = true" in taskmenu
          and 'header.text = i18n("Windows")' in taskmenu,
          "S3.5-04 the window list carries a section header")
    check('i18n("Activate: %1", label)' in taskmenu
          and 'i18n("Close: %1", label)' in taskmenu,
          "S3.5-04 each child window offers BOTH activate and close "
          "(unambiguous, self-describing entries)")
    check("closeEntry.enabled = record.isClosable === true" in taskmenu,
          "S3.5-04 per-window close respects that window's closability")
    check("TaskTools.activateWindow(record.winId, menu.tasksModel)"
          in taskmenu
          and "TaskTools.closeWindow(record.winId, menu.tasksModel)"
          in taskmenu,
          "S3.5-04 the per-window actions carry the entry's own window "
          "id into the dispatcher (per-entry closure)")
    check("function windowLabel(record, index, titleCounts): string"
          in taskmenu,
          "S3.5-04 labels come from a dedicated label function")
    check('i18n("Window %1", index + 1)' in taskmenu,
          "S3.5-04 empty titles fall back to a positional name")
    check("titleCounts[title] = (titleCounts[title] || 0) + 1;"
          in taskmenu,
          "S3.5-04 identical titles are disambiguated (the brief's "
          "distinguishing-fallback requirement)")
    check('i18n("Minimized")' in taskmenu,
          "S3.5-04 minimized windows are marked in the label")

# S3.5-05: Close All Windows — group-gated, closability-gated, and
# confirmed through a submenu built with the verified upstream nested
# menu form (a PlasmaExtras.Menu whose visualParent is the item's
# action becomes that item's submenu), with the count and application
# named in the question, an explicit confirm entry and an explicit
# cancel entry.
if taskmenu:
    check('i18n("Close All Windows")' in taskmenu,
          "S3.5-05 the group-level Close All Windows entry exists")
    check("visible: menu.isGroup && menu.windowCount > 0" in taskmenu,
          "S3.5-05 Close All Windows shows only for a group with at "
          "least one listed window")
    check("enabled: menu.isGroup && menu.windowSnapshot.isClosable"
          " === true" in taskmenu,
          "S3.5-05 Close All Windows is offered only when the group "
          "reports closability")
    check("readonly property PlasmaExtras.Menu confirmMenu:"
          in taskmenu
          and "visualParent: closeAllItem.action" in taskmenu,
          "S3.5-05 the confirmation submenu uses the verified nested-menu "
          "form (visualParent = the item's action)")
    check("i18np(" in taskmenu,
          "S3.5-05 the confirmation question names the window count "
          "(pluralized)")
    check("menu.windowCount, menu.appLabel" in taskmenu,
          "S3.5-05 the confirmation question names the application")
    check("TaskTools.closeAllWindows(menu.windowIds()," in taskmenu,
          "S3.5-05 confirming passes the listed window ids to the "
          "dispatcher's close-all")
    check('i18n("Cancel")' in taskmenu,
          "S3.5-05 the confirmation carries an explicit Cancel entry "
          "(canceling sends no close request)")
    check("separator: true\n        visible: activateItem.visible"
          in taskmenu,
          "S3.5-05 the window section is separated from the launcher "
          "section only when window actions exist")

# S3.5-06: index safety (brief § 7) — no QModelIndex is cached anywhere;
# the menu's only index resolutions remain the S3.4 reorder scan; every
# window action re-resolves its target at CLICK time by the transient
# window id; a window id is never persisted (no configuration writes,
# no launcher-list assignment, no window ids in the schema).
if taskmenu:
    check(taskmenu.count("makeModelIndex(") == 2,
          "S3.5-06 the menu still resolves indexes ONLY inside the S3.4 "
          "reorder scan (window actions delegate to the dispatcher)",
          f"found {taskmenu.count('makeModelIndex(')} call sites")
    check(re.search(r"readonly property Connections modelGuard",
                    taskmenu) is not None,
          "S3.5-06 the menu carries a model guard (the upstream property "
          "form — Connections cannot be a direct child of the menu)")
    for guard in ("function onRowsInserted(): void { menu.close(); }",
                  "function onRowsRemoved(): void { menu.close(); }",
                  "function onModelReset(): void { menu.close(); }",
                  "function onLayoutChanged(): void { menu.close(); }"):
        check(guard in taskmenu,
              f"S3.5-06 the model guard closes the menu on structural "
              f"changes ({guard.split('function on')[1].split('(')[0]})")
if tasktools:
    check("pinnedLaunchers" not in tasktools
          and "writeConfig" not in tasktools,
          "S3.5-06 the dispatcher never persists anything (transient "
          "window ids live only inside a menu's lifetime)")
    check("launcherList =" not in tasktools,
          "S3.5-06 the dispatcher never assigns the launcher list")
mainxml35 = read(PANEL_PACKAGE / "contents" / "config" / "main.xml") \
    if (PANEL_PACKAGE / "contents" / "config" / "main.xml").is_file() else ""
if mainxml35:
    check(mainxml35.count("<entry ") == 1,
          "S3.5-06 the config schema stays the S3.1 single-entry form "
          "(no window ids or other new persisted state)",
          f"found {mainxml35.count('<entry ')} entries")
    check("WinId" not in mainxml35 and "windowId" not in mainxml35,
          "S3.5-06 no window id is persisted in the configuration")

# S3.5-07: the dispatcher's open-time snapshot — group children come
# from the verified child-index form, single windows report themselves,
# launchers report nothing, and every record carries the verified
# per-window data (WinIdList first entry as the transient id, the
# Qt::DisplayRole title, the state flags).
if tasktools:
    check("function contextWindowList(row, model, tasksModel)" in tasktools,
          "S3.5-07 the dispatcher owns the open-time snapshot builder")
    check("model.IsGroupParent) {" in tasktools
          or "model.IsGroupParent)" in tasktools,
          "S3.5-07 the snapshot branches on the verified group-parent "
          "role (identification through model information, never names)")
    check("makeModelIndex(row, i)" in tasktools,
          "S3.5-07 group children are enumerated through the verified "
          "child-index form at open time")
    check("function windowRecordAt(taskIndex, position, tasksModel)"
          in tasktools,
          "S3.5-07 the per-window record builder exists")
    check("TaskManager.AbstractTasksModel.WinIdList" in tasktools
          and "winIds[0]" in tasktools,
          "S3.5-07 the record's transient id is the first WinIdList entry")
    check("tasksModel.data(taskIndex, QtDisplayRole)" in tasktools,
          "S3.5-07 the record's title comes from the DisplayRole "
          "constant (verified value, not a magic literal)")
    for role in ("IsMinimized", "IsActive", "IsClosable"):
        check(f"TaskManager.AbstractTasksModel.{role}" in tasktools,
              f"S3.5-07 the record reads the verified {role} flag")
    check('"windows": windows,' in tasktools
          and '"isGroupParent": model.IsGroupParent === true' in tasktools
          and '"isClosable": model.IsClosable === true' in tasktools,
          "S3.5-07 the snapshot carries the row's group/closable flags "
          "alongside the window records")

# S3.5-08: the host hand-off — the right-clicked delegate forwards its
# CURRENT row and live model data; the host builds the snapshot through
# the dispatcher and passes it as plain data into the lazy menu
# Component.
if s3qml:
    check("function openTaskContextMenu(delegateItem, row, model): void {"
          in s3qml,
          "S3.5-08 the opener receives the clicked row for the one-shot "
          "snapshot build (live row, click-time rule)")
    check('"windowSnapshot": TaskTools.contextWindowList(row, model, '
          'tasksModel),' in s3qml,
          "S3.5-08 the host passes the plain window snapshot into the "
          "menu (plain data; never a row or index)")
    handlers35 = qml_blocks(s3qml, "TapHandler")
    right35 = [h for h in handlers35 if "Qt.RightButton" in h]
    if len(right35) == 1:
        check("taskDelegate.index" in right35[0],
              "S3.5-08 the right handler forwards the delegate's "
              "CURRENT row to the opener")

# S3.5-09: the dispatcher's window-action contract — every action
# resolves the CURRENT target at click time by the transient window id
# (a stale entry degrades to a safe no-op, never an operation on a
# different window); activation restores minimized windows; closing is
# exactly one native close request per window, and Close All resolves
# the current top-level row and issues ONE native close on it (the
# grouping proxy's native group-close semantics); launcher management
# stays out of the dispatcher (it lives in the menu, S3.4-06).
if tasktools:
    check("function windowRowFor(winId, tasksModel)" in tasktools
          and "function windowIndexFor(winId, tasksModel)" in tasktools,
          "S3.5-09 the action-time resolvers exist (id → current row, "
          "id → current window index)")
    check("winIds.indexOf(winId) !== -1" in tasktools,
          "S3.5-09 targets are matched through the model's own window-id "
          "role data (never titles, never rows remembered from open time)")
    check("function activateWindow(winId, tasksModel)" in tasktools,
          "S3.5-09 the per-window activate action exists")
    check(re.search(r"function activateWindow\([\s\S]*?"
                    r"if \(index === undefined\) \{\s*return;", tasktools)
          is not None,
          "S3.5-09 activation aborts safely when the window is gone "
          "(stale-entry no-op)")
    check(re.search(r"function activateWindow\([\s\S]*?"
                    r"IsMinimized\) === true\) \{\s*"
                    r"tasksModel\.requestToggleMinimized\(index\);\s*\}"
                    r"[\s\S]*?tasksModel\.requestActivate\(index\);",
                    tasktools) is not None,
          "S3.5-09 activation restores a minimized window first (the "
          "verified two-request sequence)")
    check("function closeWindow(winId, tasksModel)" in tasktools,
          "S3.5-09 the per-window close action exists")
    close_block35 = re.search(r"function closeWindow\([^)]*\)\s*\{"
                               r"[\s\S]*?\n\}", tasktools)
    check(close_block35 is not None
          and "if (index === undefined) {" in close_block35.group(0)
          and close_block35.group(0).count("tasksModel.requestClose(index);") == 1
          and "requestToggle" not in close_block35.group(0),
          "S3.5-09 a single window close is exactly ONE native close "
          "request, and a stale entry is a no-op")
    check("function closeAllWindows(winIds, tasksModel)" in tasktools,
          "S3.5-09 the group close-all action exists")
    check("tasksModel.requestClose(tasksModel.makeModelIndex(row));"
          in tasktools,
          "S3.5-09 close-all issues ONE native close on the resolved "
          "top-level row (the grouping proxy's native group close)")
    for token in ("requestAddLauncher", "requestRemoveLauncher",
                  "syncLaunchers", "tasksModel.move("):
        check(token not in tasktools,
              f"S3.5-09 no '{token}' in the dispatcher (launcher "
              "management stays in the menu component)")

# S3.5-10: the S3.4 launcher management is fully preserved in the menu
# (the four entries, the reorder contract, the persistence reuse are
# S3.4-05…S3.4-09 — asserted here as the S3.5 brief's preservation
# requirement).
if taskmenu:
    for item in ("Pin to Dock", "Remove from Dock", "Move earlier",
                 "Move later"):
        check(f'i18n("{item}")' in taskmenu,
              f"S3.5-10 the S3.4 entry '{item}' is preserved")
    check("tasksModel.move(row, newPos);" in taskmenu
          and "tasksModel.syncLaunchers();" in taskmenu,
          "S3.5-10 the S3.4 reorder contract is preserved")

# S3.5-11: nothing beyond the S3.5 scope — no group popup windows, no
# previews, no drag/wheel/audio, no process-level tokens, no view
# machinery in the menu (the dynamic section is createQmlObject-only).
s35_menu_bans = ("GroupDialog", "PopupPlasmaWindow", "AppPid", "kill",
                 "preview", "PipeWire", "audio", "mpris", "Instantiator",
                 "Repeater", "ListModel", "ListView")
for token in s35_menu_bans:
    check(token not in taskmenu,
          f"S3.5-11 no '{token}' in TaskContextMenu.qml (outside the "
          "S3.5 scope)")
for token in ("GroupDialog", "PopupPlasmaWindow", "AppPid", "kill",
              "preview", "PipeWire", "mpris"):
    check(token not in tasktools,
          f"S3.5-11 no '{token}' in TaskTools.js (outside the S3.5 scope)")

# S3.5-12: the runtime kit README carries the manual matrix (the
# S1–S3.4 kit convention: statuses, safety, exact commands, rollback,
# rows mapped 1:1 to the S3.5 brief's § 11.2 matrix).
s35_readme_path = ROOT / "tests" / "s3.5" / "README.md"
if s35_readme_path.is_file():
    r35 = read(s35_readme_path)
    for marker in ("R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8",
                   "R9", "R10", "R11", "R12", "R13", "R14",
                   "NOT TESTED", "USER CONFIRMATION", "kpackagetool6"):
        check(marker in r35, f"S3.5-12 tests/s3.5/README.md contains "
                             f"'{marker}'")

# S3.5-13: S3.5_REPORT.md carries the stage contract (A–J per the S3.5
# brief § 12), the verified-API citations for every used TasksModel
# method, and one of the four verdicts.
s35_report_path = ROOT / "S3.5_REPORT.md"
if s35_report_path.is_file():
    rep35 = read(s35_report_path)
    for marker in ("A. Summary", "B. Individual window actions",
                   "C. Grouped windows", "D. Close All Windows",
                   "E. Index safety", "F. API usage", "G. Files changed",
                   "H. Tests", "I. Known limitations", "J. Git status",
                   "NOT TESTED", "USER CONFIRMATION", "requestClose"):
        check(marker in rep35, f"S3.5-13 S3.5_REPORT.md contains "
                               f"'{marker}'")
    for cite in ("tasksmodel.h:765", "tasksmodel.h:789",
                 "tasksmodel.h:994", "tasksmodel.h:114"):
        check(cite in rep35,
              f"S3.5-13 S3.5_REPORT.md cites the verified API '{cite}'")
    check(re.search(r"S3\.5 (PASSED|PASSED WITH MINOR ISSUES|BLOCKED|FAILED)",
                    rep35) is not None,
          "S3.5-13 S3.5_REPORT.md states one of the four verdicts")

# ======================================================================
# S3.6 — Integration testing, validation & performance optimization
# (the S3 closing stage). Cross-file INTEGRATION checks over the
# complete S3 implementation: the whole panel package scanned as one
# application, the QML↔dispatcher call graph, the role-mapping
# allow-lists, the menu lifecycle wiring, the S2 geometry regression
# pins, the persistence wiring, and the S3.6 kit + report contracts.
#
# Everything here stays STATIC and deterministic (the project
# convention: this validator is pure Python). The stage's BEHAVIORAL
# tests (the dispatcher exercised against a mock TasksModel, Node >=
# 18) are executed separately via tests/s3.6/run-behavior-tests.sh —
# their run result is recorded in S3.6_REPORT.md § G, not asserted
# here, so the validator never depends on a Node installation.
# ======================================================================

def _strip_qmljs(text: str) -> str:
    """Comment- and string-stripped view of a QML/JS source, for
    token scans: // and /* */ comments removed, the contents of
    '...'/"..."/`...` literals emptied (the quotes kept, so word
    boundaries stay intact). Sufficient for the identifier scans below;
    the panel sources use no regex literals."""
    out = []
    i, n = 0, len(text)
    while i < n:
        two = text[i:i + 2]
        if two == "//":
            j = text.find("\n", i)
            i = n if j == -1 else j
        elif two == "/*":
            j = text.find("*/", i + 2)
            i = n if j == -1 else j + 2
        elif text[i] in "\"'`":
            q = text[i]
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == q:
                    i += 1
                    break
                i += 1
            out.append(q + q)
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


S36_REQUIRED = [
    "panel/org.aerodock.panel/contents/ui/main.qml",
    "panel/org.aerodock.panel/contents/ui/TaskIcon.qml",
    "panel/org.aerodock.panel/contents/ui/TaskContextMenu.qml",
    "panel/org.aerodock.panel/contents/code/TaskTools.js",
    "tests/s3.6/README.md",
    "tests/s3.6/tasktools-tests.mjs",
    "tests/s3.6/run-behavior-tests.sh",
    "S3.6_REPORT.md",
    "S3_FINAL_REPORT.md",
]

# S3.6-01: the integrated S3 application and the S3.6 kit + reports are
# all present (the audit baseline: the checks below only mean
# something over the complete feature set).
for rel in S36_REQUIRED:
    check((ROOT / rel).is_file(), f"S3.6-01 required file: {rel}")

_s36_all_present = all((ROOT / rel).is_file() for rel in S36_REQUIRED)
if _s36_all_present:
    s36_main = _strip_qmljs(read(PANEL_MAIN_QML))
    s36_icon = _strip_qmljs(read(taskicon_path))
    s36_menu = _strip_qmljs(read(taskmenu_path))
    s36_tools = _strip_qmljs(read(tasktools_path))
    # S4.2 amendment (2026-12-23): the S4.2 surface component joins the
    # whole-package pin set — the single-model, no-timer, no-network and
    # no-stored-index pins below now cover GlassSurface.qml too (the
    # package grew exactly one pure-visual leaf; every intent is
    # preserved, the scan surface is larger, never smaller).
    _s36_glass_path = PANEL_UI_DIR / "GlassSurface.qml"
    s36_glass = (_strip_qmljs(read(_s36_glass_path))
                 if _s36_glass_path.is_file() else "")
    s36_panel = {"main.qml": s36_main, "TaskIcon.qml": s36_icon,
                 "TaskContextMenu.qml": s36_menu, "TaskTools.js": s36_tools,
                 "GlassSurface.qml": s36_glass}

    # S3.6-02: the single-model architecture over the WHOLE package —
    # exactly one TasksModel instantiation in total, no internal
    # libtaskmanager types, no proxy/model/view machinery, no
    # Instantiator/WorkerScript anywhere in the panel sources.
    decls36 = "".join(s36_panel.values()).count("TaskManager.TasksModel {")
    check(decls36 == 1,
          "S3.6-02 exactly one TasksModel instantiation across the "
          "whole panel package", f"found {decls36}")
    for fname36, src36 in s36_panel.items():
        for banned36 in ("LauncherTasksModel", "WindowTasksModel",
                         "TaskFilterProxyModel", "TaskGroupingProxyModel",
                         "ConcatenateTasksProxyModel",
                         "FlattenTaskGroupsProxyModel", "DelegateModel",
                         "ListModel", "ListView", "Instantiator",
                         "WorkerScript"):
            check(banned36 not in src36,
                  f"S3.6-02 no '{banned36}' in {fname36} "
                  "(single-model architecture)")

    # S3.6-03: the interaction surface as an INTEGRATION contract —
    # exactly three TapHandlers in the host delegate, one per mouse
    # button, each dispatching exactly one entry point (left → the
    # dispatcher's activateTask, middle → requestNewInstance, right →
    # the host's openTaskContextMenu; no cross-dispatch).
    handlers36 = qml_blocks(s3qml, "TapHandler")
    buttons36 = {b: 0 for b in ("Qt.LeftButton", "Qt.MiddleButton",
                                "Qt.RightButton")}
    dispatch36 = {"Qt.LeftButton": "TaskTools.activateTask",
                  "Qt.MiddleButton": "TaskTools.requestNewInstance",
                  "Qt.RightButton": "openTaskContextMenu"}
    if check(len(handlers36) == 3,
             "S3.6-03 exactly three TapHandlers in the host delegate",
             f"found {len(handlers36)}"):
        for h in handlers36:
            for b in buttons36:
                if b in h:
                    buttons36[b] += 1
                    fn36 = dispatch36[b].rsplit(".", 1)[-1]
                    check(f"{fn36}(" in h,
                          f"S3.6-03 the {b.rsplit('.', 1)[-1]} handler "
                          f"dispatches only {fn36}")
                    others36 = [f for f in dispatch36.values()
                                if f.rsplit(".", 1)[-1] != fn36
                                and f.rsplit(".", 1)[-1] + "(" in h]
                    check(not others36,
                          f"S3.6-03 the {b.rsplit('.', 1)[-1]} handler "
                          "dispatches nothing else",
                          str(others36))
        for b, cnt36 in buttons36.items():
            check(cnt36 == 1,
                  f"S3.6-03 exactly one {b} handler",
                  f"found {cnt36}")

    # S3.6-04: model role mapping — every model role READ anywhere in
    # the host is part of the verified role surface (the enum keys are
    # the QML role names, abstracttasksmodel.cpp:20-31; display and
    # decoration are the Qt roles the task models serve). The menu
    # reads roles only through the data() invocable's enum (atm.*); the
    # dispatcher only through AbstractTasksModel.*.
    roles36 = sorted(set(re.findall(r"\bmodel\.([A-Za-z]+)", s36_main)))
    allowed36 = {"AppName", "ChildCount", "IsActive",
                 "IsDemandingAttention", "IsGroupParent", "IsLauncher",
                 "IsMinimized", "IsStartup", "IsWindow", "LauncherUrl",
                 "LauncherUrlWithoutIcon", "decoration", "display"}
    bad_roles36 = [r for r in roles36 if r not in allowed36]
    check(not bad_roles36,
          "S3.6-04 every model.<role> read in main.qml is a verified "
          "role", str(bad_roles36))
    atm_tools36 = sorted(set(re.findall(
        r"AbstractTasksModel\.([A-Za-z]+)", s36_tools)))
    allowed_tools36 = {"IsActive", "IsClosable", "IsGroupParent",
                       "IsMinimized", "LastActivated", "StackingOrder",
                       "WinIdList"}
    check(set(atm_tools36) <= allowed_tools36,
          "S3.6-04 every AbstractTasksModel role in TaskTools.js is "
          "verified", str(sorted(set(atm_tools36) - allowed_tools36)))
    atm_menu36 = sorted(set(re.findall(r"AbstractTasksModel\.([A-Za-z]+)",
                                      s36_menu))
                        | set(re.findall(r"\batm\.([A-Za-z]+)", s36_menu)))
    check(set(atm_menu36) <= {"LauncherUrlWithoutIcon"},
          "S3.6-04 the menu reads roles only through the verified "
          "data() enum", str(atm_menu36))

    # S3.6-05: the QML↔dispatcher call graph — every TaskTools.<fn>
    # called from QML exists in the dispatcher, and every dispatcher
    # function is reachable (called from QML or called inside the
    # dispatcher itself): no dead functions, no undefined references.
    called_from_qml36 = set(re.findall(
        r"\bTaskTools\.([a-zA-Z]+)", s36_main + s36_menu)) - {"js"}
    defined36 = set(re.findall(r"^function ([a-zA-Z]+)", s36_tools,
                               re.M))
    check(called_from_qml36 <= defined36,
          "S3.6-05 every TaskTools function used in QML is defined in "
          "the dispatcher", str(sorted(called_from_qml36 - defined36)))
    dead36 = [f for f in defined36
              if f not in called_from_qml36
              and not re.search(rf"\b{f}\(", s36_tools.replace(
                  f"function {f}(", "function DEFINED(", 1))]
    check(not dead36,
          "S3.6-05 every dispatcher function is reachable (QML or "
          "internal call)", str(dead36))
    # the native request surface of the whole S3 implementation is
    # exactly the six verified methods — nothing else drives the model
    requests36 = sorted(set(re.findall(
        r"\b(?:tasksModel|menu\.tasksModel)\.(request[A-Za-z]+)",
        s36_main + s36_menu + s36_tools)))
    check(requests36 == ["requestActivate", "requestAddLauncher",
                          "requestClose", "requestNewInstance",
                          "requestRemoveLauncher",
                          "requestToggleMinimized"],
          "S3.6-05 the whole implementation drives the model through "
          "exactly the six verified request methods", str(requests36))

    # S3.6-06: the menu lifecycle as wired across BOTH files — created
    # lazily by the host from exactly one Component, opened with
    # openRelative(), destroying itself on Status.Closed; the menu
    # builds its dynamic entries only through Qt.createQmlObject
    # (parented to the menu); the visual leaf stays menu-free.
    check("taskMenuComponent.createObject(" in s36_main
          and ".openRelative()" in s36_main
          and len(re.findall(r"\bComponent \{", s36_main)) == 1,
          "S3.6-06 the host creates exactly one lazy menu Component "
          "(createObject + openRelative)")
    check("onStatusChanged" in s36_menu
          and "PlasmaExtras.Menu.Closed" in s36_menu
          and "menu.destroy();" in s36_menu,
          "S3.6-06 the menu destroys itself on Status.Closed")
    check("Qt.createQmlObject(" in s36_menu
          and "createObject(" not in s36_menu,
          "S3.6-06 the menu's dynamic entries are created only through "
          "Qt.createQmlObject")
    check("TaskContextMenu" not in s36_icon and "menu" not in s36_icon,
          "S3.6-06 the visual leaf (TaskIcon.qml) carries no menu")
    check("Component.onCompleted: {\n        buildWindowSection();"
          in read(taskmenu_path),
          "S3.6-06 the dynamic window section is built once, at "
          "menu-open time")

    # S3.6-07: group-child index handling — makeModelIndex call sites
    # live ONLY in the dispatcher (plus the byte-preserved two S3.4
    # reorder sites in the menu); no QML file resolves an index itself
    # and no file stores one.
    menu_idx36 = len(re.findall(r"makeModelIndex\(", s36_menu))
    main_idx36 = len(re.findall(r"makeModelIndex\(", s36_main))
    check(menu_idx36 == 2 and main_idx36 == 0,
          "S3.6-07 index resolution stays in the dispatcher (menu: the "
          "two S3.4 reorder sites; host: none)",
          f"menu {menu_idx36}, host {main_idx36}")
    for fname36, src36 in s36_panel.items():
        check("QPersistentModelIndex" not in src36
              and not re.search(r"property\s+var\s+\w*[Ii]ndex", src36),
              f"S3.6-07 no stored model index in {fname36}")

    # S3.6-08: the accepted S2 geometry regression pins (the S2 chain
    # with model-driven content — the same checks the S2 kit verified
    # on target, now over the integrated S3 sources).
    # S4.1 amendment (2026-12-18): the delegate is sized by root.effTile —
    # the S4.1 responsive effective tile (min(tileEdge, fitTile)); the
    # adaptive tileEdge stays its base (pinned by the check below), and
    # the empty-state binding is carried unchanged by the S4.1 capsule
    # spacer (the literal below still matches the capsule Item).
    check("width: root.effTile" in s36_main
          and "height: root.effTile" in s36_main,
          "S3.6-08 the delegate is sized by the responsive effTile "
          "(S4.1; the adaptive tileEdge stays its base)")
    check("dockRow.implicitWidth + 2 * internalMargin" in s36_main
          or ("n * hostFit.tile + (n - 1) * hostFit.spacing" in s36_main
              and "+ 2 * internalMargin" in s36_main),
          "S3.6-08 the panel length is content-driven (the S2 chain; the "
          "S4.1 ladder request form since 2026-12-18)")
    check("Layout.fillWidth: false" in s36_main
          and "Layout.fillHeight: false" in s36_main,
          "S3.6-08 fillWidth/fillHeight stay explicitly false")
    # DATED AMENDMENT (2026-12-25, S4.2 compositor blur edition): the
    # background is TRANSLUCENT, not disabled — see the S2-02
    # amendment note (NoBackground unconditionally disabled KWin
    # blur-behind).
    check("Plasmoid.backgroundHints: PlasmaCore.Types.TranslucentBackground"
          in s36_main,
          "S3.6-08 the system panel background stays translucent (the "
          "S4.2 compositor blur amendment)")
    check("Math.max(8, Math.min(iconSize, available))" in s36_main,
          "S3.6-08 the adaptive tileEdge clamp (8..iconSize) is intact")
    # S4.1 amendment (2026-12-18): the S3.2 empty-hint binding moves into
    # the preferred-length ternary (count === 0 → the D3 capsule length).
    check("tasksModel.count === 0" in s36_main,
          "S3.6-08 the empty-state request binds the model count "
          "(the S4.1 capsule ternary)")
    check("anchors.centerIn: parent" in s36_main,
          "S3.6-08 the dock content stays centered")

    # S3.6-09: the performance architecture over the WHOLE package —
    # zero Timers, zero interval bindings, zero polling/looping
    # constructs, zero network or background-process machinery in any
    # panel source (the static side of the § 7 audit; the runtime side
    # is the kit's measurement procedure).
    for fname36, src36 in s36_panel.items():
        check(not re.search(r"\bTimer\b", src36),
              f"S3.6-09 no Timer element in {fname36}")
        check("setInterval" not in src36 and "setTimeout" not in src36,
              f"S3.6-09 no JS interval/timeout in {fname36}")
        check("interval:" not in src36,
              f"S3.6-09 no interval property in {fname36}")
        for tok36 in ("XMLHttpRequest", "Qt.openUrlExternally",
                      "execute", "spawn"):
            check(tok36 not in src36,
                  f"S3.6-09 no '{tok36}' in {fname36} "
                  "(no processes/network from the panel)")

    # S3.6-10: the persistence wiring as an integration contract —
    # exactly one writer per direction, the startup order (the
    # persisted list applied BEFORE the view is attached), and the
    # equal-value guard that keeps writes event-proportional.
    check(len(re.findall(r"onLauncherListChanged", s36_main)) == 1,
          "S3.6-10 exactly one model→config handler")
    check(len(re.findall(r"function onPinnedLaunchersChanged", s36_main))
          == 1, "S3.6-10 exactly one config→model handler")
    check(len(re.findall(r"writeConfig\(\)", s36_main)) == 1,
          "S3.6-10 exactly one writeConfig() call (the single writer)")
    c1_36 = s36_main.find("launcherList = Plasmoid.configuration.pinnedLaunchers;")
    c2_36 = s36_main.find("dockRepeater.model = tasksModel;")
    check(c1_36 != -1 and c2_36 != -1 and c1_36 < c2_36,
          "S3.6-10 the persisted list is applied before the view "
          "attaches (the churn-control order)")
    check("JSON.stringify(Plasmoid.configuration.pinnedLaunchers)" in
          s36_main and "!== JSON.stringify(launcherList)" in s36_main,
          "S3.6-10 the equal-value guard precedes the config write")

# S3.6-11: the S3.6 runtime kit carries the integration matrix, the
# geometry regression sweep and the performance procedure — statuses,
# safety notes and the exact commands (the S1–S3.5 kit convention).
s36_readme_path = ROOT / "tests" / "s3.6" / "README.md"
if s36_readme_path.is_file():
    r36 = read(s36_readme_path)
    for marker in ("I1", "I2", "I3", "I4", "I5", "I6", "I7", "I8",
                   "I9", "I10", "I11", "I12", "I13", "I14", "I15",
                   "G1", "G2", "G3", "G4",
                   "P1", "P2", "P3", "P4", "P5", "P6",
                   "NOT TESTED", "USER CONFIRMATION", "kpackagetool6",
                   "pidstat", "smaps_rollup"):
        check(marker in r36, f"S3.6-11 tests/s3.6/README.md contains "
                             f"'{marker}'")

# S3.6-12: the behavioral test kit — the dispatcher scenario families
# are present, every dispatcher function is under test, and the test
# file is mechanically well-formed (the behavioral RUN itself is
# executed via run-behavior-tests.sh and recorded in the report).
s36_tests_path = ROOT / "tests" / "s3.6" / "tasktools-tests.mjs"
if s36_tests_path.is_file():
    t36 = read(s36_tests_path)
    for marker in ("S3.3 semantics", "S3.3 group", "S3.3 gesture",
                   "S3.5 snapshot", "S3.5 resolvers", "S3.5 action",
                   "S3.5 isolation"):
        check(marker in t36, f"S3.6-12 the behavioral tests cover "
                             f"'{marker}'")
    for fn36 in ("activateTask", "requestNewInstance", "contextWindowList",
                 "windowRowFor", "windowIndexFor", "activateWindow",
                 "closeWindow", "closeAllWindows", "groupTopTask",
                 "windowRecordAt"):
        check(re.search(rf"\b{fn36}: sandbox\.{fn36}", t36) is not None,
              f"S3.6-12 the behavioral tests bind '{fn36}' from the "
              "dispatcher under test")
    stripped36 = _strip_qmljs(t36)
    check(stripped36.count("{") == stripped36.count("}"),
          "S3.6-12 tasktools-tests.mjs braces balanced")
    s36_runner_path = ROOT / "tests" / "s3.6" / "run-behavior-tests.sh"
    if s36_runner_path.is_file():
        check("node --test" in read(s36_runner_path),
              "S3.6-12 the behavioral runner invokes node --test")

# S3.6-13: the S3 closing reports carry their contracts — S3.6_REPORT.md
# its A–J sections and one of the four verdicts; S3_FINAL_REPORT.md the
# S3-cycle summary sections; both mark runtime-not-tested items
# honestly (the project's verdict discipline).
s36_report_path = ROOT / "S3.6_REPORT.md"
if s36_report_path.is_file():
    rep36 = read(s36_report_path)
    for marker in ("A. Summary", "B. Integration status",
                   "C. Bugs and fixes", "D. Performance",
                   "E. QML and stability", "F. Geometry regression",
                   "G. Test results", "H. Files changed",
                   "I. Known limitations", "J. Git status",
                   "NOT TESTED", "USER CONFIRMATION"):
        check(marker in rep36, f"S3.6-13 S3.6_REPORT.md contains "
                               f"'{marker}'")
    check(re.search(r"S3\.6 (PASSED|PASSED WITH MINOR ISSUES|BLOCKED|FAILED)",
                    rep36) is not None,
          "S3.6-13 S3.6_REPORT.md states one of the four verdicts")
s36_final_path = ROOT / "S3_FINAL_REPORT.md"
if s36_final_path.is_file():
    fin36 = read(s36_final_path)
    for marker in ("Architecture", "Application representation",
                   "Click and window behavior", "Pinning and launcher "
                   "ordering", "Context menus", "Grouped-window management",
                   "Persistence", "Geometry", "Performance",
                   "Tested environments", "Unresolved limitations"):
        check(marker in fin36, f"S3.6-13 S3_FINAL_REPORT.md contains "
                               f"'{marker}'")

# S3.6-14: the on-target runtime run (2026-12-07, Plasma 6.7.5,
# Qt 6.11.2, Wayland — the user's S3.6 campaign) found the S3.2
# literal "Accessible.Icon" to be an INVALID member of the QML
# Accessible role enum: every delegate logged "Unable to assign
# [undefined] to QAccessible::Role" (TaskIcon.qml:71:5). The
# regression check pins the corrected literal on the comment-stripped
# source — Accessible.role: Accessible.Button, the value the upstream
# task manager (Task.qml:186) and the on-target-proven P1 DockIcon
# (DockIcon.qml:37) use — and forbids the invalid member in code.
if _s36_all_present:
    check("Accessible.role: Accessible.Button" in s36_icon,
          "S3.6-14 TaskIcon assigns the on-target-proven "
          "Accessible.role: Accessible.Button")
    check("Accessible.Icon" not in s36_icon,
          "S3.6-14 no invalid Accessible.Icon enum member in TaskIcon "
          "code (runtime-verified 2026-12-07)")

# ======================================================================
# S4.1 — Native panel integration: responsive geometry
# (IMPLEMENTATION edition — the prepared design of the 2026-12-17
# gated report, now landed: the two-level LADDER cascade of the S4
# research § 4.2.2 plus the S4.1 brief § 5 corrections.)
#
# Structural contract: the accepted S2 adaptive tileEdge stays the
# base; the pure function ladderFit(n, budget, tilePref, margin,
# spacing) is applied at TWO levels — level 1 builds the screen-bound
# fit-mode request (hostFit/requestLength; the empty model requests
# the D3 capsule length), level 2 re-runs the ladder against the
# length the panel actually provides (effFit/effTile/effSpacing, with
# the null startup guard). The 16 px floor is a SIGNAL only (tinyMode,
# never a size bound — the brief's § 5 correction of the research
# draft's max(minTile, ...)). A vertical edge renders the SAME
# delegate chain through the positioner twin dockColumn (plan W7),
# re-parenting the ONE dockRepeater imperatively. No binding loops
# (the request chain reads only n/thickness/screen geometry; the one
# root length read lives in providedLength, read by nothing upstream).
# The shipped ladderFit is equality-proven against the stage oracle
# (tests/s4.1/ladder-equality.mjs vs oracle_geometry.py) — pinned here
# structurally, executed by the kit.
#
# Dated amendments carried in the S3 sections (nothing weakened, the
# project convention): S3-10 and S3.6-08 (the content-driven length
# chain moves to the supervised ladder request form), S3.2-07 (the
# empty state moves to the capsule ternary), S3.2-08/S3.6-08 (the
# delegate takes the responsive effTile).
# ======================================================================

S41_DIR = ROOT / "tests" / "s4.1"
S41_REQUIRED = [
    "tests/s4.1/README.md",
    "tests/s4.1/oracle_geometry.py",
    "tests/s4.1/ladder-equality.mjs",
    "tests/s4.1/s4.1-eval.sh",
    "tests/s4.1/s4.1-create-multi-screen.sh",
    "tests/s4.1/js/s4.1-create-multi-screen.js",
    "tests/s4.1/s4.1-probe-config-dialog.sh",
    "tests/s4.1/s4.1-multiscreen.sh",
    "S4.1_REPORT.md",
]


def _qml_block(src: str, at: int) -> str:
    """The brace-matched body starting at/after position `at`
    (empty string when `at` is -1 or the braces never balance)."""
    if at == -1:
        return ""
    i = src.find("{", at)
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[i + 1:j]
    return ""


def _qml_prop_block(src: str, declaration: str) -> str:
    """The brace-matched binding body of a computed property."""
    return _qml_block(src, src.find(declaration))


def _fn_block(src: str, marker: str) -> str:
    """The brace-matched body of a JS function declaration."""
    return _qml_block(src, src.find(marker))


# S4.1-01: the stage kit (oracle + equality + transport + probes) and
# the report are present; the kit results dir is ignored.
for rel in S41_REQUIRED:
    check((ROOT / rel).is_file(), f"S4.1-01 required file: {rel}")

s41_gitignore = read(ROOT / ".gitignore") if (ROOT / ".gitignore").is_file() else ""
check("tests/s4.1/results/" in s41_gitignore,
      "S4.1-01 .gitignore ignores the S4.1 kit results directory")

# S4.1-02: the ladder and only the ladder computes tile/spacing — the
# pure function exists, both levels feed it, and its constants match
# the reference oracle exactly.
if s3qml:
    b_ladder = _fn_block(s3qml, "function ladderFit(")
    b_host = _qml_prop_block(s3qml, "readonly property var hostFit:")
    b_request = _qml_prop_block(s3qml, "readonly property int requestLength:")
    b_empty = _qml_prop_block(s3qml, "readonly property int emptyLength:")
    b_eff = _qml_prop_block(s3qml, "readonly property var effFit:")

    check(bool(b_ladder),
          "S4.1-02 the pure ladderFit function is declared (the one "
          "tile/spacing computation)")
    check("function ladderFit(n, budget, tilePref, margin, spacing)" in s3qml,
          "S4.1-02 the ladder signature matches the oracle's solve()")
    check(re.search(r"absMinTile:\s*8", s3qml) is not None
          and re.search(r"spacingFloor:\s*2", s3qml) is not None,
          "S4.1-02 absMinTile: 8 and spacingFloor: 2 (the oracle floor "
          "constants, equality-pinned)")
    check(re.search(r"edgeSafety:\s*24", s3qml) is not None,
          "S4.1-02 edgeSafety: 24 (the oracle's screen-edge safety)")
    check(re.search(r"emptyEdge:\s*128", s3qml) is not None,
          "S4.1-02 emptyEdge: 128 (the D3 empty-capsule candidate)")
    check("tileSpacing" in s3qml and "placeholderSpacing" not in s3qml,
          "S4.1-02 the tile gap constant is tileSpacing "
          "(the S4.1 rename; no stale name left)")
    check("ladderFit(n, avail, tileEdge" in b_host
          and "ladderFit(n, providedLength, hostFit.tile" in b_eff,
          "S4.1-02 BOTH levels feed the same ladder "
          "(level 1: the screen-bound request; level 2: the provided length)")
    check("avail = 2 * internalMargin + n" in b_host,
          "S4.1-02 level 1 carries the degenerate-screen clamp (the "
          "oracle's documented P9 exception)")
    check("n * hostFit.tile + (n - 1) * hostFit.spacing" in b_request
          and "+ 2 * internalMargin" in b_request,
          "S4.1-02 the request is content-driven through the ladder "
          "(n tiles + gaps + both margins)")
    check("Math.max(2 * internalMargin + absMinTile" in s3qml
          and "Math.min(emptyEdge, availLength)" in s3qml
          and re.search(r"readonly property int emptyLength", s3qml) is not None,
          "S4.1-02 the empty length is clamped (the oracle's E1/E2)")
    check("(fit === null) ? hostFit : fit" in b_eff,
          "S4.1-02 level 2 keeps the host sizes on the null guard "
          "(the startup guard, P7)")
    check("Math.max(1, tasksModel.count)" in b_host
          and "Math.max(1, tasksModel.count)" in b_eff,
          "S4.1-02 both levels guard the count as n = max(1, count)")

# S4.1-03: the soft 16 px floor is a SIGNAL ONLY (the brief's § 5
# correction of the research draft's max(minTile, ...)): tinyMode
# exists, never feeds a size, and no 16 px bound appears inside the
# ladder or any size binding.
if s3qml:
    b_ladder = _fn_block(s3qml, "function ladderFit(")
    check(re.search(r"readonly property bool tinyMode:\s*effTile < 16",
                    s3qml) is not None,
          "S4.1-03 tinyMode is declared as the D2 signal (effTile < 16)")
    check("16" not in b_ladder,
          "S4.1-03 no 16 px bound inside ladderFit (the only floors are "
          "absMinTile/spacingFloor — shrinking is never blocked)")
    check("minTile" not in s3qml,
          "S4.1-03 no minTile constant exists (16 px is not a bound)")
    s41_size_scopes = ("delegate: TaskIcon", "    Row {", "    Column {",
                       "Layout.preferredWidth:", "Layout.preferredHeight:",
                       "readonly property real effTile",
                       "readonly property real effSpacing")
    tiny_leak = [scope for scope in s41_size_scopes
                 if scope in s3qml
                 and "tinyMode" in _qml_block(
                     s3qml, s3qml.find(scope.split("\n")[0]))]
    check(not tiny_leak,
          "S4.1-03 tinyMode never feeds any size binding "
          "(delegate/positioners/Layout/effTile/effSpacing)", str(tiny_leak))

# S4.1-04: no binding loops — the request chain reads only independent
# inputs; the ONE host-side read of the window's length axis lives in
# providedLength, which nothing upstream reads back.
if s3qml:
    check(re.search(r"readonly property real providedLength:\s*\n?\s*"
                    r"verticalPanel \? root\.height : root\.width",
                    s3qml) is not None,
          "S4.1-04 providedLength is the one transposed length read "
          "(root.height on the vertical edge)")
    for name41 in ("readonly property var hostFit",
                   "readonly property int requestLength"):
        block41 = _qml_prop_block(s3qml, name41)
        for banned41 in ("root.width", "root.height", "providedLength",
                         "dockRow", "dockColumn", "implicitWidth",
                         "implicitHeight"):
            check(banned41 not in block41,
                  f"S4.1-04 the {name41.split()[-1]} chain never reads "
                  f"'{banned41}' (loop-free request)")
    # emptyLength is a one-line expression: internalMargin, absMinTile,
    # emptyEdge, availLength only — never the window length.
    check("providedLength" not in s3qml[
              s3qml.find("readonly property int emptyLength"):
              s3qml.find("// ---- S4.1 Level 2")]
          and re.search(r"readonly property int emptyLength:\s*\n?\s*"
                        r"Math\.max", s3qml) is not None,
          "S4.1-04 the emptyLength chain never reads 'providedLength' "
          "(loop-free request)")
    lay_w41 = s3qml[s3qml.find("Layout.preferredWidth:"):
                    s3qml.find("Layout.preferredHeight:")]
    lay_h41 = s3qml[s3qml.find("Layout.preferredHeight:"):
                    s3qml.find("    // ---- Own background")]
    for name41, block41 in (("preferredWidth", lay_w41),
                            ("preferredHeight", lay_h41)):
        for banned41 in ("root.width", "root.height", "providedLength",
                        "implicitWidth", "implicitHeight"):
            check(banned41 not in block41,
                  f"S4.1-04 Layout.{name41} never reads '{banned41}' "
                  "(the request may not depend on the window length)")
    b_ladder = _fn_block(s3qml, "function ladderFit(")
    check("root." not in b_ladder and "dockRow" not in b_ladder
          and "dockColumn" not in b_ladder,
          "S4.1-04 ladderFit stays pure (no root/positioner references "
          "— the equality test re-hosts it in a bare scope)")
    b_deleg41 = _qml_block(s3qml, s3qml.find("delegate: TaskIcon"))
    for banned41 in ("parent.width", "parent.height", "implicitWidth",
                     "implicitHeight", "scale"):
        check(banned41 not in b_deleg41,
              f"S4.1-04 the delegate never reads '{banned41}'")

# S4.1-05: the consumers — every delegate takes the uniform responsive
# slot; both positioners take the uniform gap; the empty state is the
# count ternary on the preferred length.
if s3qml:
    check("width: root.effTile" in s3qml
          and "height: root.effTile" in s3qml,
          "S4.1-05 the delegate slot is the uniform responsive effTile")
    check(s3qml.count("spacing: root.effSpacing") == 2,
          "S4.1-05 BOTH positioners (Row and the Column twin) take the "
          "uniform effSpacing")
    check("tasksModel.count === 0" in lay_w41
          and "root.emptyLength" in lay_w41
          and "root.requestLength" in lay_w41,
          "S4.1-05 the preferred length is the empty-capsule/request "
          "ternary on the model count")

# S4.1-06: the vertical twin (plan W7: the row becomes a column) and
# the one-Repeater orientation choreography.
if s3qml:
    check(re.search(r"^\s*Column\s*\{", s3qml, re.M) is not None,
          "S4.1-06 the vertical positioner twin (Column) exists")
    check("id: dockColumn" in s3qml and "id: dockRow" in s3qml,
          "S4.1-06 the positioner twins are named (dockRow/dockColumn)")
    check("visible: !root.verticalPanel" in s3qml
          and "visible: root.verticalPanel" in s3qml,
          "S4.1-06 exactly one positioner is visible per orientation")
    check(re.search(r"ColumnLayout\s*\{", s3qml) is None,
          "S4.1-06 no ColumnLayout (the S2 D3 lesson applies to both axes)")
    check("dockRepeater.parent = root.verticalPanel ? dockColumn : dockRow"
          in s3qml,
          "S4.1-06 the one Repeater is re-parented imperatively "
          "(startup, before the model attach)")
    oc41 = _qml_block(s3qml, s3qml.find("Component.onCompleted:"))
    oc41_par = oc41.find("dockRepeater.parent")
    oc41_model = oc41.find("dockRepeater.model = tasksModel")
    oc41_load = oc41.find("launcherList = Plasmoid.configuration.pinnedLaunchers")
    check(oc41_par != -1 and oc41_model != -1 and oc41_par < oc41_model,
          "S4.1-06 the startup re-parent precedes the model attach "
          "(first delegate generation lands in the right positioner)")
    check(oc41_load != -1 and oc41_load < oc41_model,
          "S4.1-06 the S3.1 order is intact (persisted list before attach)")
    check("onVerticalPanelChanged:" in s3qml
          and "dockRepeater.model = null" in s3qml,
          "S4.1-06 the edge-move choreography re-parents and re-attaches "
          "the one Repeater")
    check("dockRepeater === null" in s3qml,
          "S4.1-06 the choreography is construction-safe (null guard)")

# S4.1-07: the banned-technique list of the brief (§ 2) over the new
# code — no effects/shaders/layering in the panel host (the whole-
# package Timer/polling bans of S3.6-09 keep holding over the file).
if s3qml:
    for banned41 in ("ShaderEffect", "MultiEffect", "FastBlur",
                     "layer:", "layer.enabled"):
        check(banned41 not in s3qml,
              f"S4.1-07 no '{banned41}' in the panel host "
              "(no effects/layering — S4.2 scope)")

# S4.1-08: the oracle + the equality test — the shipped ladder is the
# verified algorithm, not a lookalike.
s41_oracle_path = S41_DIR / "oracle_geometry.py"
s41_oracle = read(s41_oracle_path) if s41_oracle_path.is_file() else ""
if s41_oracle:
    for marker41 in ("def solve(", "def host_cascade(", "def eff_cascade(",
                     "def empty_length(", "--emit-cases", "EDGE_SAFETY = 24",
                     "EMPTY_EDGE = 128", "ABS_MIN = 8", "SPACING_FLOOR = 2",
                     "MIN_TILE = 16"):
        check(marker41 in s41_oracle,
              f"S4.1-08 the reference oracle defines '{marker41}'")
    # the QML constants must equal the oracle's (a static twin of the
    # runtime equality assertion)
    check(re.search(r"absMinTile:\s*8", s3qml) is not None
          and "ABS_MIN = 8" in s41_oracle
          and re.search(r"spacingFloor:\s*2", s3qml) is not None
          and "SPACING_FLOOR = 2" in s41_oracle,
          "S4.1-08 the QML floor constants match the oracle's")
s41_eq_path = S41_DIR / "ladder-equality.mjs"
s41_eq = read(s41_eq_path) if s41_eq_path.is_file() else ""
if s41_eq:
    for marker41 in ("function ladderFit(", "main.qml", "oracle_geometry.py",
                     "--emit-cases", "absMinTile", "spacingFloor"):
        check(marker41 in s41_eq,
              f"S4.1-08 the equality test binds '{marker41}' (the REAL "
              "shipped ladder against the oracle)")

# S4.1-09: the kit scripts are safe by construction (the S1/S2/S3
# conventions; the multi-screen helper and the inspector are read-only,
# the creators back up first, the probe never touches the product tree).
for rel41 in ("s4.1-eval.sh", "s4.1-create-multi-screen.sh",
              "s4.1-probe-config-dialog.sh", "s4.1-multiscreen.sh"):
    p41 = S41_DIR / rel41
    if p41.is_file():
        src41 = read(p41)
        check(src41.startswith("#!"), f"S4.1-09 {rel41} has a shebang")
        # the probe script carries a long documentation header before its
        # strict-mode line (verified: set -euo pipefail at line 38) — the
        # convention is the STRICT MODE ITSELF, not its line number.
        check(any(line.startswith("set -e")
                  for line in src41.splitlines()[:60]),
              f"S4.1-09 {rel41} uses strict mode (set -e)")
check("[AERODOCK-S4.1]" in read(S41_DIR / "s4.1-eval.sh")
      and "[AERODOCK-S4.1]" in read(S41_DIR / "s4.1-probe-config-dialog.sh")
      and "[AERODOCK-S4.1]" in read(S41_DIR / "js" / "s4.1-create-multi-screen.js"),
      "S4.1-09 the kit tags its output with [AERODOCK-S4.1]")
check("s1-backup-config.sh" in read(S41_DIR / "s4.1-create-multi-screen.sh"),
      "S4.1-09 the multi-screen creator backs up the config first")
ms41 = read(S41_DIR / "s4.1-multiscreen.sh")
check("kwriteconfig6" not in ms41 and "sed -i" not in ms41,
      "S4.1-09 the multi-screen inspector is read-only")
probe41 = read(S41_DIR / "s4.1-probe-config-dialog.sh")
check("org.aerodock.panel.probe" in probe41 and "--remove-teardown" in probe41,
      "S4.1-09 the config-dialog probe runs under its own throwaway id "
      "and is fully removable")
check("mktemp" in probe41,
      "S4.1-09 the probe builds only in a temp dir (the product tree is "
      "never the experiment)")

# S4.1-10: the constraint pins — nothing Plasma owns gets an
# AeroDock-side setting; the product keeps NO config UI before S4.6.
check(not (PANEL_UI_DIR / "configGeneral.qml").is_file()
      and not (PANEL_UI_DIR / "config.qml").is_file(),
      "S4.1-10 no config UI in the product package "
      "(S4.6 designs it, informed by the probe)")

# S4.1-11: the kit README carries the runtime matrix (W1–W12 mapped to
# the brief's § 10–§ 11 scenarios), the § 0 status banner of the landed
# implementation, the S3.6 § G.5 closer and the honest-status markers.
s41_readme_path = S41_DIR / "README.md"
if s41_readme_path.is_file():
    r41 = read(s41_readme_path)
    for marker41 in ("W1", "W2", "W3", "W4", "W5", "W6", "W7", "W8",
                     "W9", "W10", "W11", "W12",
                     "G.5", "NOT TESTED", "USER CONFIRMATION",
                     "kpackagetool6", "Rollback", "oracle_geometry.py",
                     "ladder-equality.mjs"):
        check(marker41 in r41,
              f"S4.1-11 tests/s4.1/README.md contains '{marker41}'")

# S4.1-12: S4.1_REPORT.md carries the stage contract and one of the
# four verdicts, and records the § G.5 gate status explicitly.
s41_report_path = ROOT / "S4.1_REPORT.md"
if s41_report_path.is_file():
    rep41 = read(s41_report_path)
    for marker41 in ("A. Summary", "B. The responsive geometry model",
                     "C. Implementation",
                     "D. Empty state and vertical orientation",
                     "E. Tests", "F. Research checks", "G. Multi-screen",
                     "H. Known limitations and decisions",
                     "I. User checklist", "J. Git status",
                     "NOT TESTED", "USER CONFIRMATION", "G.5",
                     "ladderFit", "oracle"):
        check(marker41 in rep41,
              f"S4.1-12 S4.1_REPORT.md contains '{marker41}'")
    check(re.search(r"S4\.1 (PASSED|PASSED WITH MINOR ISSUES|BLOCKED|FAILED)",
                    rep41) is not None,
          "S4.1-12 S4.1_REPORT.md states one of the four verdicts")

# ======================================================================
# S4.2 — Liquid Glass Surface (the S4 research § 4.3 Option A)
# ======================================================================
# The stage contract (S4_IMPLEMENTATION_PLAN § S4.2): the S2/S3 inline
# background Rectangle is replaced by the component
# contents/ui/GlassSurface.qml — drawn ONLY with QtQuick primitives
# (Rectangle + radius + border + Gradient; the plan's "QML primitives
# only" API list), carrying every tuning parameter as ONE named
# property set (the plan's single tuning point). NO compositor blur —
# the verified fact: with the NoBackground hint (kept),
# PanelView::updateMask() explicitly disables blur-behind and
# background contrast for this window (plasma-workspace 6.8.4
# panelview.cpp:1378-1382, re-verified against 6.7.5), so the
# translucency IS the documented fallback the brief sanctioned; no
# real-blur claim is pinned or made. No effects, shaders, layers,
# timers, Canvas, images or network in the surface; no new imports
# beyond QtQuick; no config keys, no settings UI before S4.6; the
# S4.1 geometry chain untouched.
#
# Dated amendments carried above (nothing weakened, the convention):
# S2-02 (the rounded-background pin follows the radius into
# GlassSurface.qml) and the S3.6 whole-package scan set (the surface
# component joins the single-model / no-timer / no-network /
# no-stored-index pins).
#
# COMPONENT INTEGRATION EDITION 2 (2026-12-24, the glossy / viscous
# material): the shipped visual design is the SUPPLIED standalone
# component (the authoritative implementation, integrated as-is;
# GLASS_COMPONENT_INTEGRATION_REPORT.md documents the integration).
# It replaces component edition 1, which rendered as a flat grey
# plate (one uniform fill, no material depth — the user's reported
# defect). DATED AMENDMENT: the primitive set now includes Rectangle
# gradients (the supplied component's material treatment — still
# pure QtQuick, still no shaders/effects/layers/timers/images); the
# "flat, uniformly translucent stack" wording of the original stage
# contract is superseded accordingly. The edition-2 stack, in paint
# order: the three broad low-alpha border-only shadow bands
# (shadowSpread1..3 x shadowAlpha1..3, master shadowOpacity) grown
# around the capsule; the dark multi-stop vertical glass body (six
# GradientStops scaled by glassOpacity, opacity bodyDepth); three
# curved translucent gradient reflections (upperReflection /
# sideReflection / lowerReflection); ONE continuous perimeter rim
# (rimWidth x rimOpacity); a restrained lower-edge glint.
#
# COMPONENT INTEGRATION EDITION 3 (2026-12-25, the compositor blur
# edition — the user's second report): edition 2 without real blur
# read as a nearly opaque plate (a Wayland panel cannot see the
# wallpaper under it, so the blur must be the COMPOSITOR's job), and
# the light glint was reported as frozen at the empty-dock size.
# DATED AMENDMENTS, both against the original stage contract:
#   * the blur story is REVERSED: the host enables KWin blur-behind
#     by retiring NoBackground (Plasmoid.backgroundHints is now
#     TranslucentBackground — with any non-NoBackground hint,
#     PanelView::updateMask() calls KWindowEffects::enableBlurBehind(
#     this, m_theme.blurBehindEnabled(), mask) with the shell frame's
#     mask; the theme gate defaults to TRUE — verified against
#     plasma-workspace master shell/panelview.cpp and libplasma
#     theme.h) and the instance declares compositorBlur: true (the
#     0.52 blur translucency; 0.90 the honest no-blur fallback). The
#     stock translucent panel background under the glass is the
#     accepted, documented price of the QML-only path.
#   * the primitive set grows again, exactly as the SUPPLIED edition
#     needs it: TWO Canvas paint handlers (the ring shadows and the
#     glass face), ONE ShaderEffectSource + ONE MultiEffect + ONE
#     layer-enabled mask Item — but ONLY inside the optional
#     in-window `backdrop` blur block (a host alternative the dock
#     itself never uses: a Wayland panel has no visible background to
#     grab). The bans stay for everything else (no raw ShaderEffect,
#     no timers, no input handlers, no network, no images) and the
#     sanctioned elements are COUNT-pinned below — nothing weakened.
#   * the glint defect is answered structurally: every face layer is
#     painted from the live width/height through paintKey (which
#     includes width/height), and the preview generator now carries a
#     scaling SELF-CHECK that fails the run when the lower-edge light
#     does not track the dock width (S4.2-17).
# The edition-3 stack: three ring-shadow layers (spread/alpha table,
# t^2 falloff) around the capsule; the dark glass tint; the soft top
# light; ONE broad diagonal sheen; ONE hairline rim gradient
# (brightest top-left / bottom-right); a thin inner highlight. The
# host-integration pins (S4.2-06/07) keep their edition-independent
# form; the S4.2-03/04/05 pins below describe THIS stack.

S42_GLASS_QML = PANEL_UI_DIR / "GlassSurface.qml"
S42_DIR = ROOT / "tests" / "s4.2"
S42_REQUIRED = [
    "panel/org.aerodock.panel/contents/ui/GlassSurface.qml",
    "tests/s4.2/README.md",
    "tests/s4.2/surface-preview.py",
    "S4.2_REPORT.md",
    "S4.2_VISUAL_REFINEMENT_REPORT.md",
    "GLASS_COMPONENT_INTEGRATION_REPORT.md",
    "S4.2_COMPOSITOR_BLUR_REPORT.md",
]

# S4.2-01: the stage kit (visual acceptance + tuning procedure + the
# preview generator) and the report are present; the kit results dir
# is ignored.
for rel in S42_REQUIRED:
    check((ROOT / rel).is_file(), f"S4.2-01 required file: {rel}")

s42_gitignore = read(ROOT / ".gitignore") if (ROOT / ".gitignore").is_file() else ""
check("tests/s4.2/results/" in s42_gitignore,
      "S4.2-01 .gitignore ignores the S4.2 kit results directory")

if S42_GLASS_QML.is_file():
    s42_raw = read(S42_GLASS_QML)
    s42 = _strip_qmljs(s42_raw)   # token scans: comments/strings out
    s42_main_raw = read(PANEL_MAIN_QML) if PANEL_MAIN_QML.is_file() else ""
    s42_main = _strip_qmljs(s42_main_raw)

    # S4.2-02: the component form — a pure visual leaf.
    # (Component edition 3, 2026-12-25: the supplied compositor-blur
    # component carries the SPDX line, its root id is "root" (the
    # leaf-pin bans HOST identifiers), and its import set grew to
    # exactly QtQuick + QtQuick.Effects — the DATED AMENDMENT the
    # edition needs for the Canvas paint handlers and the optional
    # backdrop path; nothing else is imported.)
    check("SPDX-License-Identifier" in s42_raw
          and "GPL-3.0-or-later" in s42_raw,
          "S4.2-02 GlassSurface.qml carries the SPDX header")
    check(re.search(r"^Item \{", s42_raw, re.M) is not None,
          "S4.2-02 GlassSurface root is a plain Item")
    check(len(re.findall(r"^import ", s42_raw, re.M)) == 2
          and "import QtQuick" in s42_raw
          and "import QtQuick.Effects" in s42_raw,
          "S4.2-02 GlassSurface imports exactly QtQuick + "
          "QtQuick.Effects (the edition-3 amendment: Canvas + the "
          "optional backdrop path)")
    check(s42_raw.count("{") == s42_raw.count("}"),
          "S4.2-02 GlassSurface.qml braces balanced",
          f"{s42_raw.count('{')} vs {s42_raw.count('}')}")
    for tok42 in ("Plasmoid", "PlasmaCore", "Kirigami", "TaskManager",
                  "tasksModel", "screenGeometry", "configuration",
                  "dockRow", "dockColumn", "dockRepeater", "verticalPanel",
                  "effTile", "dockBackground"):
        check(tok42 not in s42,
              f"S4.2-02 GlassSurface is a self-contained leaf "
              f"(no host reference '{tok42}')")

    # S4.2-03: the INTEGRATED component stack (edition 3, 2026-12-25,
    # the supplied compositor-blur component — the authoritative
    # visual implementation; edition 1's flat plate, edition 2's
    # glossy gradient stack and the earlier in-house editions are all
    # superseded) — TWO Canvas paint handlers plus the OPTIONAL
    # in-window backdrop block, in paint order: the ring-shadow Canvas
    # (three spread/alpha layers grown around the capsule), the
    # backdrop Item (visible only when a backdrop is set — never in
    # the dock), and the glass-face Canvas (tint, top light, one
    # diagonal sheen, the hairline rim gradient, the inner highlight).
    check(s42_raw.count("Canvas {") == 2
          and s42_raw.count("id: shade") == 1
          and s42_raw.count("id: face") == 1,
          "S4.2-03 the stack is exactly 2 Canvas handlers (shade + face)")
    check(re.search(r"// Shadow: smooth rings strictly outside the glass",
                    s42_raw) is not None
          and re.search(r"// Tint, light and rim", s42_raw) is not None,
          "S4.2-03 the two Canvas handlers are the shadow rings and the "
          "tint/light/rim face (paint order)")
    # the blur paths: compositorBlur (the dock's path) and backdrop
    # (the host alternative the dock never sets)
    check("property bool compositorBlur: false" in s42_raw,
          "S4.2-03 the component declares the compositorBlur host flag "
          "(the compositor blur path)")
    check("property real blurAmount: 1.0" in s42_raw,
          "S4.2-03 the backdrop path carries its blurAmount tuning "
          "property")
    check("glassOpacity: backdrop || compositorBlur ? 0.52 : 0.90"
          in s42_raw,
          "S4.2-03 the glass translucency is the blur-mode ternary "
          "(0.52 with a blur path, 0.90 the honest fallback)")
    # the ring-shadow layer table: exactly three [spread, alpha, drop]
    check(len(re.findall(r"\[\s*root\.shadowSpread\d\s*,\s*"
                          r"root\.shadowAlpha\d\s*,\s*\d+\s*\]", s42_raw))
          == 3,
          "S4.2-03 exactly 3 shadow ring layers (spread/alpha/drop table)")
    check("const t = 1 - (i + 0.5) / spread" in s42_raw
          and "alpha * t * t * root.shadowOpacity" in s42_raw
          and "-o + drop * i / spread" in s42_raw,
          "S4.2-03 the ring falloff contract: t^2 alpha, grown rings, "
          "the drop offset (one soft halo)")
    check("ctx.lineWidth = 1.15" in s42_raw,
          "S4.2-03 the ring stroke stays the 1.15 px hairline")
    # the face: tint + top light + sheen + rim + inner highlight
    check("ctx.fillStyle = Qt.rgba(c.r, c.g, c.b, root.glassOpacity)"
          in s42_raw,
          "S4.2-03 the face tints with glassTint x glassOpacity")
    for grad42, stops42 in (("top", 3), ("sheen", 2), ("rim", 5),
                            ("inner", 3)):
        check(len(re.findall(rf"{grad42}\.addColorStop\(", s42_raw))
              == stops42,
              f"S4.2-03 the '{grad42}' gradient carries exactly "
              f"{stops42} stops")
    check("const top = ctx.createLinearGradient(0, 0, 0, h)" in s42_raw
          and "const inner = ctx.createLinearGradient(0, 0, 0, h)"
          in s42_raw,
          "S4.2-03 the top light and the inner highlight are vertical "
          "gradients")
    check("const sheen = ctx.createLinearGradient(0, 0, w * 0.45, "
          "h * 1.6)" in s42_raw,
          "S4.2-03 the sheen is ONE broad diagonal gradient")
    check("const rim = ctx.createLinearGradient(0, 0, w, h)" in s42_raw
          and "ctx.lineWidth = root.rimWidth" in s42_raw
          and "root.path(ctx, o, o, w - 2 * o, h - 2 * o, r - o)"
          in s42_raw,
          "S4.2-03 the hairline rim is ONE continuous perimeter stroke "
          "with the diagonal gradient (no nested outline)")
    check("root.path(ctx, 1.5, 1.5, w - 3, h - 3, r - 1.5)" in s42_raw
          and re.search(r"ctx\.lineWidth = 1\s*$", s42_raw, re.M)
          is not None,
          "S4.2-03 the thin inner highlight strokes inside the rim "
          "(the edge thickness)")
    # THE GLINT ANSWER (the edition-2 user report): every face layer
    # repaints from the LIVE geometry through paintKey.
    check("readonly property string paintKey: [width, height, glassTint,"
          in s42_raw
          and "onPaintKeyChanged: { shade.requestPaint(); "
              "face.requestPaint() }" in s42_raw,
          "S4.2-03 paintKey includes width AND height and drives BOTH "
          "Canvas repaints (the light follows every dock resize — the "
          "edition-2 frozen-glint defect answered)")
    # the optional backdrop block: only reachable when a host sets it
    check("visible: root.backdrop !== null" in s42_raw
          and "sourceItem: root.backdrop" in s42_raw
          and "live: false" in s42_raw,
          "S4.2-03 the backdrop grab is fully gated by a host-provided "
          "backdrop (never live, never automatic)")
    check("function refresh() {" in s42_raw
          and "grab.scheduleUpdate()" in s42_raw
          and s42_raw.count("Qt.callLater(refresh)") == 6,
          "S4.2-03 the backdrop refresh is event-driven (callLater on "
          "geometry/backdrop changes — no timers, no polling)")
    check("Math.min(radius, Math.min(width, height) / 2)" in s42_raw,
          "S4.2-03 the accepted S2 radius clamp is preserved "
          "(effectiveRadius caps at half the shorter edge)")
    for gone42 in ("outlineOpacity", "glowInset", "glowOpacity",
                   "highlightInset", "highlightY", "highlightHeight",
                   "highlightOpacity", "shadowAlphaNear", "shadowGrowNear",
                   "washAlpha", "washTop", "rimInset", "shadowGrow",
                   "surfaceColor", "surfaceOpacity", "cornerRadius",
                   "depthOpacity"):
        check(gone42 not in s42_raw,
              f"S4.2-03 the prior-edition API '{gone42}' is fully "
              f"removed (no renamed residue)")

    # S4.2-04: the technique bans over the surface (the S4-wide static
    # ban list — plus the plan's "no Image / no texture asset" route).
    # DATED AMENDMENT (edition 3, 2026-12-25): the supplied
    # compositor-blur component is Canvas-painted and carries ONE
    # optional in-window backdrop blur path (ShaderEffectSource +
    # MultiEffect + one layer-enabled mask Item, reachable ONLY when a
    # host sets `backdrop` — the dock never does). Those primitives
    # are sanctioned and COUNT-pinned here and in S4.2-03; everything
    # else stays banned, including the RAW ShaderEffect element.
    for banned42 in ("FastBlur", "GaussianBlur", "DropShadow",
                     "OpacityMask", "QtGraphicalEffects", "Qt5Compat",
                     "Timer", "MouseArea", "TapHandler", "HoverHandler",
                     "WheelHandler", "AnimatedImage", "XMLHttpRequest",
                     "Behavior", "Connections"):
        check(banned42 not in s42,
              f"S4.2-04 no '{banned42}' in GlassSurface.qml")
    check(re.search(r"\bShaderEffect\b", s42) is None,
          "S4.2-04 no RAW ShaderEffect element (only the backdrop "
          "block's ShaderEffectSource — the edition-3 amendment)")
    check(s42.count("ShaderEffectSource") == 1
          and s42.count("MultiEffect") == 1,
          "S4.2-04 the sanctioned backdrop primitives are count-pinned "
          "(one ShaderEffectSource, one MultiEffect — the optional "
          "in-window blur path only)")
    check(len(re.findall(r"\blayer\b", s42)) == 1
          and "layer.enabled: true" in s42,
          "S4.2-04 exactly one layer usage: the backdrop mask Item "
          "(the edition-3 amendment; no scene-graph layering elsewhere)")
    check(re.search(r"\bImage\b", s42) is None,
          "S4.2-04 no Image element in GlassSurface.qml (no texture "
          "asset: the texture layer is deliberately omitted, "
          "S4.2_REPORT.md documents the reason)")
    check("http" not in s42,
          "S4.2-04 no network tokens in GlassSurface.qml")

    # S4.2-05: the tuning constants — ONE place (the component's public
    # API, the supplied edition-3 defaults ARE the stage set), nothing
    # scattered. DATED AMENDMENT (edition 3, 2026-12-25): glassOpacity
    # left the literal set (it is the blur-mode ternary, pinned in
    # S4.2-03); blurAmount (the backdrop path) and frost (the kept-for-
    # compatibility no-op) join it; the ring alphas/spreads and the rim
    # are EXACT-pinned — stronger than the edition-2 ranges, because
    # the supplied canvas material retuned them for t^2 ring strokes
    # (0.20/0.14/0.05 over 4/14/28 px — outside the old border-rect
    # windows on purpose).
    S42_PROPS = {
        "glassTint": "color", "radius": "real",
        "rimWidth": "real", "rimOpacity": "real",
        "bodyDepth": "real", "upperReflection": "real",
        "lowerReflection": "real", "sideReflection": "real",
        "frost": "real", "blurAmount": "real",
        "shadowOpacity": "real", "shadowAlpha1": "real",
        "shadowAlpha2": "real", "shadowAlpha3": "real",
        "shadowSpread1": "int", "shadowSpread2": "int",
        "shadowSpread3": "int",
    }
    s42_vals = {}
    for name42, typ42 in S42_PROPS.items():
        m42 = re.search(rf"property {typ42} {name42}:\s*"
                        rf"(\"[^\"]*\"|[-\w.]+)", s42_raw)
        check(m42 is not None,
              f"S4.2-05 the tuning property '{name42}' is declared "
              f"(the one tuning point)")
        if m42 is not None:
            s42_vals[name42] = m42.group(1).strip('"')

    def _e42(name42):
        return float(s42_vals.get(name42, "nan"))

    if s42_vals:
        # the supplied edition-3 defaults, EXACT
        check(_e42("radius") == 24.0,
              "S4.2-05 radius = 24 (the supplied default; the S2 "
              "clamp still caps it)")
        check(_e42("rimWidth") == 1.0,
              "S4.2-05 rimWidth = 1 px (the hairline stays)")
        check(_e42("rimOpacity") == 0.50,
              "S4.2-05 rimOpacity = 0.50 (the supplied default)")
        check(_e42("frost") == 0.0,
              "S4.2-05 frost = 0 (kept for compatibility, unused)")
        check(_e42("blurAmount") == 1.0,
              "S4.2-05 blurAmount = 1.0 (the backdrop path's default)")
        # the ring-shadow falloff order: innermost strongest, spreads
        # growing strictly outward (one merged halo, no contour lines)
        s42a = [_e42(a) for a in
                ("shadowAlpha1", "shadowAlpha2", "shadowAlpha3")]
        check(s42a == [0.20, 0.14, 0.05],
              "S4.2-05 the ring alphas are exactly 0.20/0.14/0.05 "
              "(the supplied t^2 falloff set, strictly decreasing)")
        s42s = [int(_e42(s)) for s in
                ("shadowSpread1", "shadowSpread2", "shadowSpread3")]
        check(s42s == [4, 14, 28],
              "S4.2-05 the ring spreads are exactly 4/14/28 px "
              "(strictly increasing outward)")
        check(_e42("shadowOpacity") == 1.0,
              "S4.2-05 shadowOpacity = 1.0 (the master default)")
        # sanity windows for the light masters
        check(0.0 <= _e42("bodyDepth") <= 1.0,
              "S4.2-05 bodyDepth inside [0, 1]")
        for refl42 in ("upperReflection", "sideReflection",
                       "lowerReflection"):
            check(0.0 <= _e42(refl42) <= 1.2,
                  f"S4.2-05 {refl42} inside [0, 1.2]")
        check(s42_vals.get("glassTint", "").startswith("#"),
              "S4.2-05 the glass tint is a fixed hex constant "
              "(wallpaper/theme-independent identity)")

    check("readonly property color dockBackgroundColor" not in s42_main
          and "readonly property int dockBackgroundOpacity" not in s42_main
          and "readonly property int dockCornerRadius" not in s42_main,
          "S4.2-05 the S2.4 background constants moved OUT of main.qml "
          "(no duplicated tuning point)")
    check("root.dockBackgroundColor" not in s42_main
          and "root.dockCornerRadius" not in s42_main
          and "root.dockBackgroundOpacity" not in s42_main,
          "S4.2-05 no stale background binding remains in main.qml")
    check("Qt.rgba" not in s42_main,
          "S4.2-05 no scattered alpha literals remain in main.qml "
          "(every surface value lives in GlassSurface.qml)")

    # S4.2-06: the integration — the instance replaces the S2/S3
    # background block, behind the content, with the geometry contract.
    check("GlassSurface {" in s42_main_raw,
          "S4.2-06 main.qml instantiates the GlassSurface component")
    _glass_block42 = _qml_block(s42_main_raw, s42_main_raw.find("GlassSurface {"))
    check("id: dockBackground" in _glass_block42
          and "anchors.fill: parent" in _glass_block42,
          "S4.2-06 the instance keeps the dockBackground id and fills "
          "the containment (the S2 geometry contract)")
    check("compositorBlur: true" in _glass_block42,
          "S4.2-06 the instance declares the compositor path "
          "(compositorBlur: true — the 0.52 blur translucency)")
    check("backdrop" not in _glass_block42,
          "S4.2-06 the instance never sets an in-window backdrop (a "
          "Wayland panel cannot see the wallpaper — the compositor "
          "path is the only real one)")
    check(not re.search(r"^\s*(width|height|x|y):", _glass_block42, re.M),
          "S4.2-06 the instance sets no own geometry (follows the parent)")
    check("glassOpacity" not in _glass_block42
          and "radius" not in _glass_block42
          and "rimOpacity" not in _glass_block42
          and "bodyDepth" not in _glass_block42
          and "upperReflection" not in _glass_block42
          and "sideReflection" not in _glass_block42
          and "lowerReflection" not in _glass_block42,
          "S4.2-06 the instance overrides no tuning property "
          "(the component defaults ARE the stage set; compositorBlur "
          "is the blur-mode declaration, not a tuning knob)")
    check(s42_main_raw.find("GlassSurface {") != -1
          and s42_main_raw.find("GlassSurface {")
          < s42_main_raw.find("id: dockRow")
          < s42_main_raw.find("id: dockColumn"),
          "S4.2-06 the surface is declared before the content "
          "(painted behind the dock row/column)")

    # S4.2-07: the surface requests NOTHING of the layout system.
    check(re.search(r"Layout\.", s42) is None,
          "S4.2-07 GlassSurface uses no Layout attached properties")
    # edition-3 amendment: the head region ends at the first Canvas
    # handler now (the edition-2 Rectangle stack is gone); the root
    # itself still declares only implicit fallback sizes.
    _head42 = s42_raw[s42_raw.find("Item {"):s42_raw.find("Canvas {")]
    check(not re.search(r"^\s*(width|height|x|y):", _head42, re.M),
          "S4.2-07 the component root declares no hard width/height/x/y "
          "(implicit fallback sizes only; sized by its anchors at the "
          "use site)")

    # S4.2-08: the stage adds no settings and no schema change.
    _s42_schema = read(PANEL_SCHEMA) if PANEL_SCHEMA.is_file() else ""
    check(len(re.findall(r"<entry name=", _s42_schema)) == 1,
          "S4.2-08 the config schema still has exactly one key "
          "(no surface settings before S4.6)")

    # S4.2-09: the package grew by exactly one file; the SVG artwork
    # route was not taken (pure-QML stack — the documented decision).
    _ui_names42 = sorted(p.name for p in PANEL_UI_DIR.iterdir()
                         if p.is_file()) if PANEL_UI_DIR.is_dir() else []
    check(_ui_names42 == ["GlassSurface.qml", "TaskContextMenu.qml",
                          "TaskIcon.qml", "main.qml"],
          "S4.2-09 the panel ui dir is exactly main/TaskIcon/"
          f"TaskContextMenu/GlassSurface ({_ui_names42})")
    check(not (PANEL_PACKAGE / "contents" / "images").exists(),
          "S4.2-09 no image assets shipped (pure-QML layer stack)")

    # S4.2-10: the preview generator follows the constants from the
    # shipped component (the ladder-equality discipline for S4.2).
    s42_preview_src = read(S42_DIR / "surface-preview.py") \
        if (S42_DIR / "surface-preview.py").is_file() else ""
    check("[AERODOCK-S4.2]" in s42_preview_src,
          "S4.2-10 the preview generator carries the stage banner")
    check("GlassSurface.qml" in s42_preview_src
          and "glassOpacity" in s42_preview_src,
          "S4.2-10 the preview generator parses the component's "
          "constants (single source of truth)")

# S4.2-11: the report contract (the brief's 14 required sections).
s42_report_path = ROOT / "S4.2_REPORT.md"
if s42_report_path.is_file():
    rep42 = read(s42_report_path)
    for marker42 in ("Summary", "Files changed", "APIs", "transparency",
                     "blur", "outline", "shadow", "inner glow",
                     "highlight", "texture", "Performance",
                     "Static validation", "Automated",
                     "Runtime verification", "Known limitations",
                     "Regressions", "Install", "Rollback", "NOT TESTED",
                     "USER CONFIRMATION", "V6", "GlassSurface",
                     "S4.3", "NoBackground"):
        check(marker42 in rep42,
              f"S4.2-11 S4.2_REPORT.md contains '{marker42}'")
    check(re.search(r"S4\.2 (PASSED|PASSED WITH MINOR ISSUES|BLOCKED|FAILED)",
                    rep42) is not None,
          "S4.2-11 S4.2_REPORT.md states one of the four verdicts")

# S4.2-12: the kit README contract — the visual acceptance matrix
# (V1-V6), the tuning procedure and the rollback.
s42_readme_path = S42_DIR / "README.md"
if s42_readme_path.is_file():
    s42_readme = read(s42_readme_path)
    for marker42 in ("[AERODOCK-S4.2]", "V1", "V2", "V3", "V4", "V5",
                     "V6", "kpackagetool6", "Rollback", "tuning",
                     "previews"):
        check(marker42 in s42_readme,
              f"S4.2-12 tests/s4.2/README.md contains '{marker42}'")

# S4.2-13: the REFINEMENT report contract (the 2026-12-23 second
# edition) — the cause analysis of the reported visual defects, the
# element-by-element removal record, and the honest verification split.
s42_ref_report_path = ROOT / "S4.2_VISUAL_REFINEMENT_REPORT.md"
if s42_ref_report_path.is_file():
    ref42 = read(s42_ref_report_path)
    for marker42 in ("triple outline", "horizontal line",
                     "cause", "GlassSurface", "removed", "wash",
                     "rim", "reference", "Files changed",
                     "Performance", "Static", "Automated",
                     "NOT TESTED", "USER CONFIRMATION", "V6",
                     "limitations", "Rollback"):
        check(marker42 in ref42,
              f"S4.2-13 S4.2_VISUAL_REFINEMENT_REPORT.md contains "
              f"'{marker42}'")
    check(ref42.count("no real background blur") >= 1
          or "translucency" in ref42,
          "S4.2-13 the refinement report keeps the honest no-blur "
          "statement")
    check(re.search(r"S4\.2 REFINEMENT (PASSED|PASSED WITH MINOR ISSUES|"
                    r"BLOCKED|FAILED)", ref42) is not None,
          "S4.2-13 S4.2_VISUAL_REFINEMENT_REPORT.md states one of the "
          "four verdicts")

# S4.2-14: the COMPONENT INTEGRATION report contract (edition 2,
# 2026-12-24, the glossy / viscous material) — the supplied standalone
# component is the authoritative visual implementation; the report
# records the verbatim swap, the preserved host contract
# (geometry/stacking/no-input) and the honest verification split
# (static vs Plasma runtime).
s42_int_report_path = ROOT / "GLASS_COMPONENT_INTEGRATION_REPORT.md"
if s42_int_report_path.is_file():
    int42 = read(s42_int_report_path)
    for marker42 in ("GlassSurface", "dockBackground", "verbatim",
                     "glossy", "viscous", "reflection", "gradient",
                     "Files changed", "Static", "Automated",
                     "NOT TESTED", "USER CONFIRMATION", "blur",
                     "Rollback", "no input", "shadow"):
        check(marker42 in int42,
              f"S4.2-14 GLASS_COMPONENT_INTEGRATION_REPORT.md contains "
              f"'{marker42}'")
    check(int42.count("no real background blur") >= 1
          or "translucency" in int42,
          "S4.2-14 the integration report keeps the honest no-blur "
          "statement")
    check(re.search(r"INTEGRATION (PASSED|PASSED WITH MINOR ISSUES|"
                    r"BLOCKED|FAILED)", int42) is not None,
          "S4.2-14 GLASS_COMPONENT_INTEGRATION_REPORT.md states one of "
          "the four verdicts")

# S4.2-15: the compositor blur HOST integration (edition 3, 2026-12-25)
# — the QML-only mechanism that enables KWin blur-behind: the hint
# flip (NoBackground unconditionally DISABLED blur in
# PanelView::updateMask) plus the instance declaration.
if PANEL_MAIN_QML.is_file():
    s42_blur_main = read(PANEL_MAIN_QML)
    s42_blur_main_stripped = _strip_qmljs(s42_blur_main)
    check("Plasmoid.backgroundHints: PlasmaCore.Types."
          "TranslucentBackground" in s42_blur_main,
          "S4.2-15 main.qml sets TranslucentBackground (KWin "
          "blur-behind enabled — the compositor blur edition)")
    check("NoBackground" not in s42_blur_main_stripped,
          "S4.2-15 the NoBackground contract is fully retired from "
          "main.qml (it unconditionally disabled blur-behind)")
    check("KWindowEffects::enableBlurBehind" in s42_blur_main,
          "S4.2-15 the verified PanelView mechanism is documented at "
          "the hint site (KWindowEffects::enableBlurBehind)")
    check("compositorBlur: true" in s42_blur_main_stripped,
          "S4.2-15 the GlassSurface instance declares the compositor "
          "path (compositorBlur: true)")

# S4.2-16: the COMPOSITOR BLUR report contract (edition 3, 2026-12-25)
# — the mechanism evidence (PanelView updateMask, the Panel.qml hint
# mapping, the theme gate), the trade-off record (the stock background
# under the glass), the glint defect analysis and the honest
# verification split.
s42_blur_report_path = ROOT / "S4.2_COMPOSITOR_BLUR_REPORT.md"
if s42_blur_report_path.is_file():
    blur42 = read(s42_blur_report_path)
    for marker42 in ("compositorBlur", "TranslucentBackground",
                     "blur-behind", "PanelView", "updateMask",
                     "blurBehindEnabled", "paintKey", "glint",
                     "GlassSurface", "backdrop", "Files changed",
                     "Performance", "Static", "Automated",
                     "NOT TESTED", "USER CONFIRMATION", "Rollback",
                     "limitations", "S4.2", "V7", "V8"):
        check(marker42 in blur42,
              f"S4.2-16 S4.2_COMPOSITOR_BLUR_REPORT.md contains "
              f"'{marker42}'")
    check(re.search(r"COMPOSITOR BLUR (PASSED|PASSED WITH MINOR ISSUES|"
                    r"BLOCKED|FAILED)", blur42) is not None,
          "S4.2-16 S4.2_COMPOSITOR_BLUR_REPORT.md states one of the "
          "four verdicts")

# S4.2-17: the preview generator contract (edition 3) — the Canvas
# stack parser, the compositor-blur SIMULATION (with the documented
# approximations), the no-blur fallback preview, and the SCALING
# SELF-CHECK that answers the edition-2 glint report.
s42_gen_path = S42_DIR / "surface-preview.py"
if s42_gen_path.is_file():
    gen42 = read(s42_gen_path)
    for marker42 in ("[AERODOCK-S4.2]", "parse_canvas", "glassOpacityBlur",
                     "compositor", "scaling_self_check", "extent ratio",
                     "refusing to write previews", "noblur",
                     "shadowSpread", "addColorStop"):
        check(marker42 in gen42,
              f"S4.2-17 surface-preview.py contains '{marker42}'")
    check("make_wallpaper" in gen42 and "GaussianBlur" in gen42,
          "S4.2-17 the generator simulates the compositor blur on the "
          "wallpaper region behind the capsule (documented "
          "approximation)")

# ---------------------------------------------------------------- summary
print()
if FAILURES:
    print(f"FAILED: {len(FAILURES)} of {CHECKS} checks failed:")
    for failure in FAILURES:
        print(f"  - {failure}")
    sys.exit(1)
print(f"OK: all {CHECKS} checks passed.")
