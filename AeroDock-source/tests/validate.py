#!/usr/bin/env python3
"""AeroDock P0 structural validation.

Automated checks A1-A6 from docs/03-verification-plan.md. Runs anywhere
(Python 3 stdlib only) because the development sandbox has no Qt6/KDE
toolchain; runtime checks are the on-target B-checks.

Usage: python3 tests/validate.py   (from the AeroDock repo root)
"""

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "package"

failures = []
passes = []


def check(ok, ident, detail=""):
    (passes if ok else failures).append((ident, detail))
    print(("PASS" if ok else "FAIL"), ident, detail)


# ---------------------------------------------------------------- A1 metadata
meta_path = PKG / "metadata.json"
try:
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    kp = meta.get("KPlugin", {})
    ok = (
        kp.get("Id") == "com.aerodock.plasma"
        and kp.get("Name") == "AeroDock"
        and kp.get("Category")
        and meta.get("KPackageStructure") == "Plasma/Applet"
        and meta.get("X-Plasma-API-Minimum-Version") == "6.0"
    )
    check(ok, "A1 metadata.json keys", f"id={kp.get('Id')}")
except Exception as e:  # noqa: BLE001
    check(False, "A1 metadata.json keys", str(e))

# Plasma-6-forbidden metadata keys
if meta_path.exists():
    txt = meta_path.read_text(encoding="utf-8")
    check(
        "X-Plasma-MainScript" not in txt and "X-Plasma-API\"" not in txt,
        "A4a no forbidden metadata keys",
    )

# ------------------------------------------------------------- A2 kcfg schema
kcfg_path = PKG / "contents" / "config" / "main.xml"
try:
    tree = ET.parse(kcfg_path)
    root = tree.getroot()
    # kcfg files carry a default xmlns; match entries in any namespace
    has_file = any(e.tag.endswith("kcfgfile") for e in root)
    entries = [e for e in root.iter() if e.tag.endswith("entry")]
    check(has_file and entries, "A2 main.xml well-formed",
          f"entries={[e.get('name') for e in entries]}")
    # every entry needs a type and a default
    ok = all(e.get("type")
             and any(c.tag.endswith("default") for c in e)
             for e in entries)
    check(ok, "A2b entries have type+default")
except Exception as e:  # noqa: BLE001
    check(False, "A2 main.xml well-formed", str(e))

# --------------------------------------------------------------- A3 QML checks
qml_path = PKG / "contents" / "ui" / "main.qml"
try:
    qml = qml_path.read_text(encoding="utf-8")
    stripped = re.sub(r"/\*.*?\*/", "", qml, flags=re.S)
    stripped = re.sub(r"//[^\n]*", "", stripped)

    check(re.search(r"^\s*PlasmoidItem\s*\{", stripped, re.M) is not None,
          "A3a root is PlasmoidItem")

    braces = stripped.count("{") - stripped.count("}")
    parens = stripped.count("(") - stripped.count(")")
    brackets = stripped.count("[") - stripped.count("]")
    check(braces == parens == brackets == 0,
          "A3b balanced delimiters", f"{{}}{braces} (){parens} []{brackets}")

    imports = re.findall(r"^import\s+(\S+)", stripped, re.M)
    versioned_kde = [i for i in imports
                     if i.startswith("org.kde.") and re.search(r"\d+\.\d+$", i)]
    check(not versioned_kde, "A3c unversioned KDE imports",
          f"bad={versioned_kde}")

    # required modules for the skeleton
    need = ["QtQuick", "org.kde.plasma.plasmoid",
            "org.kde.taskmanager"]
    check(all(any(i.startswith(n) for i in imports) for n in need),
          "A3d required imports present", f"imports={imports}")
except Exception as e:  # noqa: BLE001
    check(False, "A3 QML checks", str(e))

# ------------------------------------------------- A4 forbidden QML patterns
forbidden = [
    (r"PlasmaCore\.Units", "PlasmaCore.Units → Kirigami.Units"),
    (r"PlasmaCore\.IconItem", "PlasmaCore.IconItem → Kirigami.Icon"),
    (r"PlasmaCore\.DataSource", "DataSource → Plasma5Support.DataSource"),
    (r"PlasmaCore\.SortFilterModel", "→ KItemModels.KSortFilterProxyModel"),
    (r"\bTimer\s*\{", "polling Timer (ADR-004)"),
    (r"X-Plasma-MainScript", "removed in Plasma 6"),
]
for qml_file in sorted((PKG / "contents" / "ui").glob("*.qml")):
    src = qml_file.read_text(encoding="utf-8")
    for pat, why in forbidden:
        check(re.search(pat, src) is None,
              f"A4 no forbidden pattern in {qml_file.name}", why)

# ------------------------------------- A5 verified-API allowlist for main.qml
VERIFIED_TASKSMODEL_PROPS = {
    "count", "launcherList", "launcherCount", "virtualDesktop",
    "screenGeometry", "activity", "filterByVirtualDesktop",
    "filterByCurrentVirtualDesktop", "filterByScreen", "filterByActivity",
    "filterNotMinimized", "sortMode", "separateLaunchers", "groupMode",
    "groupInline", "activeTask", "anyTaskDemandsAttention",
}
VERIFIED_TASKSMODEL_METHODS = {
    "requestActivate", "requestNewInstance", "requestClose",
    "requestToggleMinimized", "requestToggleMaximized",
    "requestToggleFullScreen", "requestVirtualDesktops",
    "requestAddLauncher", "requestRemoveLauncher", "launcherPosition",
    "makeModelIndex", "syncLaunchers",
}
try:
    used_props = set(re.findall(r"tasksModel\.(\w+)", qml))
    unknown = {p for p in used_props
               if p not in VERIFIED_TASKSMODEL_PROPS
               and p not in VERIFIED_TASKSMODEL_METHODS}
    check(not unknown, "A5 only verified TasksModel APIs used",
          f"unknown={sorted(unknown) if unknown else 'none'}")
except Exception as e:  # noqa: BLE001
    check(False, "A5 API allowlist", str(e))

# ---------------------------------------------------------------- A6 CMake
cml = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
check("plasma_install_package(package ${PLUGIN_ID})" in cml
      or re.search(r"plasma_install_package\(package", cml),
      "A6 CMake plasma_install_package")
check("string(JSON PLUGIN_ID GET ${METADATA} KPlugin Id)" in cml,
      "A6b plugin id read from metadata")

# ------------------------------------------------------------------ summary
print(f"\n{len(passes)} passed, {len(failures)} failed")
if failures:
    for ident, detail in failures:
        print("  FAILED:", ident, detail)
    sys.exit(1)
sys.exit(0)
