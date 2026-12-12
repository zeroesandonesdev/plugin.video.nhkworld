#!/usr/bin/env python3
"""Build and validate an installable Kodi ZIP for this add-on.

Usage:
    python3 tools/build_zip.py            # validate sources, build dist/<id>-<version>.zip, validate the ZIP
    python3 tools/build_zip.py --check    # validate sources only, build nothing
    python3 tools/build_zip.py --tag v1.2.3   # also fail unless the tag matches addon.xml's version

Standard library only, so it runs the same locally and in GitHub Actions.
Exit status is non-zero if any validation fails. Warnings never fail the build.
"""

import argparse
import ast
import fnmatch
import io
import os
import re
import subprocess
import sys
import time
import warnings
import xml.etree.ElementTree as ET
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")

# Paths (relative to the repo root, '/'-separated) that never go into the ZIP.
# Directory patterns match the directory and everything under it.
EXCLUDE_DIRS = [
    ".git", ".github", ".vscode", ".idea", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".tox", ".venv", "venv", "dist", "tools", "tests", "build",
]
EXCLUDE_FILES = [
    ".git*", ".editorconfig", ".DS_Store", "Thumbs.db", "desktop.ini",
    "*.pyc", "*.pyo", "*.swp", "*.swo", "*~", "*.bak", "*.tmp", "*.orig",
    "*.rej", "*.log", "*.zip", "*.md", "requirements*.txt",
]

# Kodi 20 (Nexus) and Kodi 21 (Omega) both ship xbmc.python 3.0.1.
# A requirement above that will refuse to install; below 3.0.0 is the Python 2 API.
XBMC_PYTHON_MIN = (3, 0, 0)
XBMC_PYTHON_MAX = (3, 0, 1)

# Third-party Python modules and the Kodi add-on that provides each one.
MODULE_ADDONS = {
    "requests": "script.module.requests",
    "urllib3": "script.module.urllib3",
    "six": "script.module.six",
    "bs4": "script.module.beautifulsoup4",
    "simplejson": "script.module.simplejson",
    "dateutil": "script.module.dateutil",
    "inputstreamhelper": "script.module.inputstreamhelper",
}
# Modules Kodi provides itself.
KODI_MODULES = {"xbmc", "xbmcgui", "xbmcplugin", "xbmcaddon", "xbmcvfs", "xbmcdrm"}


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def ok(self, msg):
        print(f"  ok    {msg}")

    def warn(self, msg):
        self.warnings.append(msg)
        print(f"  WARN  {msg}")

    def error(self, msg):
        self.errors.append(msg)
        print(f"  FAIL  {msg}")


def parse_version(text):
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(?:[~+.-].*)?", text or "")
    return tuple(int(x) for x in m.groups()) if m else None


def excluded(rel):
    parts = rel.split("/")
    for d in parts[:-1]:
        if any(fnmatch.fnmatch(d, p) for p in EXCLUDE_DIRS):
            return True
    return any(fnmatch.fnmatch(parts[-1], p) for p in EXCLUDE_FILES)


def collect_files():
    """Files to package, relative to ROOT. Uses git's file list when available,
    so untracked scratch files never leak into a release."""
    try:
        out = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=ROOT, check=True, capture_output=True,
        ).stdout.decode("utf-8")
        files = [f for f in out.split("\0") if f and os.path.isfile(os.path.join(ROOT, f))]
    except (OSError, subprocess.CalledProcessError):
        files = []
        for dirpath, dirnames, filenames in os.walk(ROOT):
            for name in filenames:
                files.append(os.path.relpath(os.path.join(dirpath, name), ROOT).replace(os.sep, "/"))
    return sorted(f for f in files if not excluded(f))


def source_date():
    """Timestamp for ZIP entries, so the same commit always gives the same ZIP."""
    if os.environ.get("SOURCE_DATE_EPOCH"):
        return int(os.environ["SOURCE_DATE_EPOCH"])
    try:
        return int(subprocess.run(["git", "log", "-1", "--format=%ct"], cwd=ROOT,
                                  check=True, capture_output=True, text=True).stdout.strip())
    except (OSError, subprocess.CalledProcessError, ValueError):
        return int(time.time())


# ---------------------------------------------------------------- validation

def check_addon_xml(data, rep, label="addon.xml"):
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        rep.error(f"{label} is not valid XML: {e}")
        return None
    if root.tag != "addon":
        rep.error(f"{label}: root element is <{root.tag}>, expected <addon>")
        return None
    rep.ok(f"{label} is valid XML")
    for attr in ("id", "version", "name", "provider-name"):
        if not root.get(attr):
            rep.error(f"{label}: missing required attribute '{attr}'")
    if root.get("id") and not re.fullmatch(r"[a-z0-9_.\-]+", root.get("id")):
        rep.error(f"{label}: id '{root.get('id')}' should be lowercase letters, digits, '.', '_' or '-'")
    if root.get("version") and not parse_version(root.get("version")):
        rep.error(f"{label}: version '{root.get('version')}' is not MAJOR.MINOR.PATCH")
    return root


def referenced_files(root):
    refs = []
    for ext in root.findall("extension"):
        lib = ext.get("library")
        if lib:
            refs.append((lib, f"extension {ext.get('point')} library"))
        assets = ext.find("assets")
        if assets is not None:
            for el in assets:
                if el.text and el.text.strip():
                    refs.append((el.text.strip(), f"asset <{el.tag}>"))
        for tag in ("icon", "fanart", "screenshot"):  # pre-assets style metadata
            for el in ext.findall(tag):
                if el.text and el.text.strip():
                    refs.append((el.text.strip(), f"<{tag}>"))
    return refs


def check_references(root, files, rep):
    fileset = set(files)
    for path, what in referenced_files(root):
        if path in fileset:
            rep.ok(f"{what} -> {path} exists")
        else:
            rep.error(f"{what} -> {path} is missing (or excluded from the package)")
    for f in files:
        if f.startswith("resources/") and f.endswith(".xml"):
            try:
                ET.parse(os.path.join(ROOT, f))
                rep.ok(f"{f} is valid XML")
            except ET.ParseError as e:
                rep.error(f"{f} is not valid XML: {e}")
    referenced = {p for p, _ in referenced_files(root)}
    for f in files:
        if re.search(r"\.(png|jpe?g|gif)$", f, re.I) and f not in referenced:
            # Images may be loaded from code; only warn if no source file names it.
            name = os.path.basename(f)
            used = any(name in open(os.path.join(ROOT, p), encoding="utf-8", errors="replace").read()
                       for p in files if p.endswith((".py", ".xml")))
            if not used:
                rep.warn(f"{f} is not referenced by addon.xml or any source file (packaged anyway)")


def check_python(files, rep):
    imports = set()
    texts = {}
    for f in files:
        if not f.endswith(".py"):
            continue
        src = open(os.path.join(ROOT, f), encoding="utf-8").read()
        texts[f] = src
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                tree = compile(src, f, "exec", ast.PyCF_ONLY_AST)
            except SyntaxError as e:
                rep.error(f"{f}:{e.lineno}: syntax error: {e.msg}")
                continue
        rep.ok(f"{f} compiles")
        for w in caught:
            rep.warn(f"{f}:{w.lineno}: {w.category.__name__}: {str(w.message).split('.')[0]}")
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                imports.add(node.module.split(".")[0])
    return imports, texts


def check_dependencies(root, imports, texts, rep):
    requires = {}
    req = root.find("requires")
    for imp in (req.findall("import") if req is not None else []):
        requires[imp.get("addon")] = imp
    if "xbmc.python" not in requires:
        rep.error("requires: no xbmc.python import (Kodi will not run the add-on)")
    else:
        v = parse_version(requires["xbmc.python"].get("version"))
        if not v:
            rep.error("requires: xbmc.python has no valid version")
        elif v < XBMC_PYTHON_MIN:
            rep.error(f"requires: xbmc.python {requires['xbmc.python'].get('version')} is the Python 2 API; Kodi 20/21 need 3.0.0+")
        elif v > XBMC_PYTHON_MAX:
            rep.error(f"requires: xbmc.python {requires['xbmc.python'].get('version')} is newer than Kodi 20/21 provide (3.0.1)")
        else:
            rep.ok(f"requires: xbmc.python {requires['xbmc.python'].get('version')} is satisfied by Kodi 20 and 21 (3.0.1)")
    for name, imp in requires.items():
        if name == "xbmc.python":
            continue
        if not parse_version(imp.get("version")):
            rep.error(f"requires: {name} has no valid version")
        else:
            rep.ok(f"requires: {name} {imp.get('version')}")

    stdlib = set(getattr(sys, "stdlib_module_names", ())) | {"resources"}
    for mod in sorted(imports):
        if mod in KODI_MODULES or mod in stdlib:
            continue
        addon = MODULE_ADDONS.get(mod)
        if addon and addon in requires:
            rep.ok(f"import {mod} is provided by required {addon}")
        elif addon:
            rep.error(f"import {mod} needs <import addon=\"{addon}\"/> in addon.xml")
        else:
            rep.warn(f"import {mod}: not stdlib or a known Kodi module; make sure an add-on provides it")
    for name in sorted(requires):
        if name.startswith("script.module.") and not any(MODULE_ADDONS.get(m) == name for m in imports):
            rep.warn(f"requires: {name} is declared but nothing imports its module")

    all_src = "\n".join(texts.values())
    guarded = re.search(r"System\.(AddonIsEnabled|HasAddon)\(inputstream\.adaptive\)", all_src)
    if "inputstream.adaptive" in all_src and "inputstream.adaptive" not in requires and not guarded:
        rep.warn("code plays through inputstream.adaptive but addon.xml does not require it; "
                 "playback depends on the user already having it installed and enabled")


def validate_sources(rep):
    print("Validating sources")
    path = os.path.join(ROOT, "addon.xml")
    if not os.path.isfile(path):
        rep.error("addon.xml not found at the repository root")
        return None, []
    root = check_addon_xml(open(path, "rb").read(), rep)
    if root is None:
        return None, []
    files = collect_files()
    if not any(f.upper().startswith(("LICENSE", "LICENCE")) for f in files):
        rep.error("no LICENSE/LICENCE file in the package file list")
    check_references(root, files, rep)
    imports, texts = check_python(files, rep)
    check_dependencies(root, imports, texts, rep)
    return root, files


# ---------------------------------------------------------------- build

def build_zip(addon_id, version, files):
    os.makedirs(DIST, exist_ok=True)
    out = os.path.join(DIST, f"{addon_id}-{version}.zip")
    stamp = time.gmtime(max(source_date(), 315532800))[:6]  # ZIP can't store dates before 1980
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        dirs = sorted({"/".join(f.split("/")[:i]) for f in files for i in range(1, f.count("/") + 1)})
        for d in [""] + dirs:
            info = zipfile.ZipInfo(f"{addon_id}/{d + '/' if d else ''}", stamp)
            info.external_attr = (0o40755 << 16) | 0x10
            zf.writestr(info, b"")
        for f in files:
            info = zipfile.ZipInfo(f"{addon_id}/{f}", stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            with open(os.path.join(ROOT, f), "rb") as fh:
                zf.writestr(info, fh.read())
    with open(out, "wb") as fh:
        fh.write(buf.getvalue())
    return out


def validate_zip(path, addon_id, version, rep):
    print(f"Validating {os.path.relpath(path, ROOT)}")
    expected = f"{addon_id}-{version}.zip"
    if os.path.basename(path) != expected:
        rep.error(f"ZIP is named {os.path.basename(path)}, expected {expected}")
    with zipfile.ZipFile(path) as zf:
        bad = zf.testzip()
        if bad:
            rep.error(f"corrupt entry in ZIP: {bad}")
        names = zf.namelist()
        tops = {n.split("/")[0] for n in names}
        if tops == {addon_id}:
            rep.ok(f"single top-level directory: {addon_id}/")
        else:
            rep.error(f"top-level entries are {sorted(tops)}, expected only {addon_id}/")
        for need in ("addon.xml", "default.py"):
            if f"{addon_id}/{need}" in names:
                rep.ok(f"{addon_id}/{need} present")
            else:
                rep.error(f"{addon_id}/{need} missing")
        for n in names:
            if "\\" in n or n.startswith("/") or ".." in n.split("/"):
                rep.error(f"unsafe path in ZIP: {n}")
            rel = n[len(addon_id) + 1:].rstrip("/")
            if rel and excluded(rel + ("/x" if n.endswith("/") else "")):
                rep.error(f"excluded file made it into the ZIP: {n}")
        inner = check_addon_xml(zf.read(f"{addon_id}/addon.xml"), rep, label="addon.xml inside ZIP")
        if inner is not None:
            if inner.get("id") != addon_id or inner.get("version") != version:
                rep.error("addon.xml inside ZIP does not match the ZIP name")
            for p, what in referenced_files(inner):
                if f"{addon_id}/{p}" not in names:
                    rep.error(f"ZIP is missing {what} -> {p}")
            rep.ok("every file addon.xml references is inside the ZIP")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="validate sources only")
    ap.add_argument("--tag", help="git tag being released; must be <version> or v<version>")
    args = ap.parse_args()

    rep = Report()
    root, files = validate_sources(rep)
    if root is None:
        return 1
    addon_id, version = root.get("id"), root.get("version")

    if args.tag is not None:
        if args.tag.lstrip("v") == version:
            rep.ok(f"tag {args.tag} matches addon.xml version {version}")
        else:
            rep.error(f"tag {args.tag} does not match addon.xml version {version}")

    if rep.errors:
        print(f"\n{len(rep.errors)} error(s); not building.")
        return 1
    if args.check:
        print(f"\nSources OK ({len(rep.warnings)} warning(s)).")
        return 0

    out = build_zip(addon_id, version, files)
    validate_zip(out, addon_id, version, rep)
    if rep.errors:
        os.remove(out)
        print(f"\n{len(rep.errors)} error(s); removed {os.path.relpath(out, ROOT)}.")
        return 1
    print(f"\nBuilt {os.path.relpath(out, ROOT)} ({len(files)} files, "
          f"{os.path.getsize(out):,} bytes, {len(rep.warnings)} warning(s)).")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.write(f"zip={os.path.relpath(out, ROOT)}\nversion={version}\naddon_id={addon_id}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
