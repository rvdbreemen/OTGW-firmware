#!/usr/bin/env python3
"""TASK-3896: SAME_BINARY_PATHS in scripts/buildledger.py names every file that can change a flashed image.

Two builds count as the same binary when the diff over SAME_BINARY_PATHS is empty. A build input that is missing from
that list lets a changed binary pass on the soak of another one. This test derives the inputs from the build itself:
platformio.ini (hooks, partition table, include and library folders), build.bat and build.sh (the packages they install)
and the string literals and imports of build.py and of every script it uses. A new build script or patch file turns it
red until somebody adds it to the list, or to NOT_AN_INPUT with the reason.

What it does not see: a file whose name is put together at run time, and anything outside the repository (the downloaded
platform and libraries are pinned in platformio.ini).

Run: python tests/test_buildledger_image_inputs.py
"""
import ast
import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import buildledger as BL  # noqa: E402

# Files that build.py names but that do not change the app, LittleFS or safeboot image or the partition table.
NOT_AN_INPUT = {
    "scripts/check_app_size.py": "reads the finished image",
    "scripts/check_ble_iram.py": "reads the finished image",
    "scripts/check_freertos_flash.py": "reads the finished image",
    "scripts/check_heap_flash.py": "reads the finished image",
    "scripts/check_iram_trim.py": "reads the finished image",
    "scripts/check_nothrow_new.py": "reads the finished image",
    "scripts/check_rtc_layout.py": "reads the finished image",
    "scripts/submodule_check.py": "stops the build or lets it go on",
    "scripts/buildledger.py": "writes the ledger line after the build",
    "scripts/otgw_capture.py": "ships next to the images in the flash zip",
    "scripts/capture-mqtt-debug.bat": "ships next to the images in the flash zip",
    "scripts/capture-mqtt-debug.sh": "ships next to the images in the flash zip",
    "scripts/capture-mqtt-debug-macos.sh": "ships next to the images in the flash zip",
    "flash_otgw.bat": "ships next to the images in the flash zip",
    "flash_otgw.sh": "ships next to the images in the flash zip",
    ".github/": "scripts/autoinc-semver.py names it as a folder to skip",
    "docs/": "scripts/autoinc-semver.py names it as a folder to skip",
    "example-api/": "scripts/autoinc-semver.py names it as a folder to skip",
    "hardware/": "scripts/autoinc-semver.py names it as a folder to skip",
    "bin/": "only the word bin in build.py, not the folder",
}
# Folders whose files are looked at one by one; the folder itself is too wide for the list.
FILE_BY_FILE = {"scripts", "tests"}


def tracked():
    out = subprocess.run(["git", "-C", str(REPO), "ls-files"], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return out.splitlines()


def covered(path):
    return any(path == p or (p.endswith("/") and (path + "/").startswith(p)) for p in BL.SAME_BINARY_PATHS)


def python_names(rel):
    """(imported module names, string literals) of one Python file; comments and docstrings are left out."""
    tree = ast.parse((REPO / rel).read_text(encoding="utf-8"))
    docs = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
    imports, texts = set(), set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            imports |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            imports.add(n.module.split(".")[0])
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
            texts.add(n.value)
    return imports, texts


def derived_inputs():
    """{path: who names it}. A folder ends in a slash."""
    files = tracked()
    top = {f.split("/")[0] for f in files if "/" in f}
    known = set(files)
    # a bare name counts for a file in the root, under scripts/ or in a test fixture; src/ is in the list as a whole
    by_name = {}
    for f in files:
        if "/" not in f or f.startswith(("scripts/", "tests/fixtures/")):
            by_name.setdefault(f.rsplit("/", 1)[-1], []).append(f)
    found = {}
    todo = ["build.py"]
    ini = re.sub(r"(?m)^\s*;.*$", "", (REPO / "platformio.ini").read_text(encoding="utf-8"))
    for hook in re.findall(r"\b(?:pre|post):(\S+)", ini):
        found.setdefault(hook, "platformio.ini")
        todo.append(hook)
    for value in re.findall(r"(?m)^\s*board_build\.partitions\s*=\s*(\S+)", ini):
        found.setdefault(value, "platformio.ini")
    for value in re.findall(r"(?m)^\s*(?:-I|(?:src_dir|data_dir|lib_extra_dirs)\s*=\s*)([\w./-]+)", ini):
        found.setdefault(value.rstrip("/") + "/", "platformio.ini")
    for starter in ("build.bat", "build.sh"):
        for name in re.findall(r"requirements[\w-]*\.txt", (REPO / starter).read_text(encoding="utf-8")):
            if name in known:
                found.setdefault(name, starter)
    found.update({"platformio.ini": "build.py", "build.py": "build.bat", "build.bat": "the user", "build.sh": "the user"})
    seen = set()
    while todo:
        rel = todo.pop()
        if rel in seen or rel in NOT_AN_INPUT:
            continue
        seen.add(rel)
        imports, texts = python_names(rel)
        hits = {f for name in imports for f in (f"scripts/{name}.py", f"{name}.py") if f in known}
        for text in texts:
            hits |= set(by_name.get(text, ()))
            if text in top and text not in FILE_BY_FILE:
                hits.add(text + "/")
        for hit in hits:
            found.setdefault(hit, rel)
            if hit.endswith(".py"):
                todo.append(hit)
    return found


class ImageInputs(unittest.TestCase):
    maxDiff = None
    @classmethod
    def setUpClass(cls):
        cls.found = derived_inputs()

    def test_every_derived_input_is_in_the_list(self):
        missing = {p: who for p, who in sorted(self.found.items()) if p not in NOT_AN_INPUT and not covered(p)}
        self.assertEqual(missing, {}, "add these to SAME_BINARY_PATHS, or to NOT_AN_INPUT with the reason")

    def test_the_derivation_finds_what_a_build_uses(self):
        # without this the test above could pass because the derivation finds nothing
        for path in ("scripts/patches/espasyncwebserver-3.11.2-parse-heap-floor.patch", "scripts/espasyncws_accept_patch.py",
                     "scripts/ble_iram_ld.py", "scripts/autoinc-semver.py", "tests/fixtures/otgw_simulation.builtin.log",
                     "partitions_otgw_esp32.csv", "include/", "i18n/", "safeboot/", "config.py", "requirements-build.txt"):
            self.assertIn(path, self.found)

    def test_every_patch_file_is_used_by_a_build_script(self):
        for path in tracked():
            if path.startswith("scripts/patches/"):
                self.assertIn(path, self.found)

    def test_the_lists_name_no_file_that_is_gone(self):
        files = tracked()
        for path in (*BL.SAME_BINARY_PATHS, *NOT_AN_INPUT):
            if path != "data/":                                 # Robert's literal list; data/ is under src/
                self.assertTrue(any(f == path or (path.endswith("/") and f.startswith(path)) for f in files), path)

    def test_a_file_is_not_in_both_lists(self):
        self.assertEqual([p for p in NOT_AN_INPUT if covered(p)], [])


if __name__ == "__main__":
    unittest.main()
