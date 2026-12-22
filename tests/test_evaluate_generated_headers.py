#!/usr/bin/env python3
"""TASK-3638: evaluate.py --quick catches a stale generated PROGMEM header.

Commit 67f86848f changed src/OTGW-firmware/settingsHelp.h without the regenerated settingsHelpGz.h; nothing in the push
gate noticed, and the beta.694 build regenerated the header and left the tree dirty. The quick gate now runs
tests/test_progmem_assets_deflated.py (0.2 s) through check_generated_headers_current().

Checks, on a copy of the repo parts the test reads:
1. the copy as it is on dev: the check passes and prints its one PASS line;
2. the help JSON edited without a regenerate: the check FAILs and names the stale header;
3. the check is called by evaluate_all(quick=True).
Run: python tests/test_evaluate_generated_headers.py
"""
import io
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def load_evaluate():
    sys.path.insert(0, str(REPO))                       # evaluate.py imports config.py next to it
    import evaluate
    return evaluate


class GeneratedHeadersInQuickGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ev = load_evaluate()

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="evgen3638-"))
        fw_src = REPO / "src" / "OTGW-firmware"
        fw_dst = self.tmp / "src" / "OTGW-firmware"
        fw_dst.mkdir(parents=True)
        for p in fw_src.iterdir():                      # top-level sources only: the test reads .h and .ino here
            if p.is_file():
                shutil.copy2(p, fw_dst / p.name)
        shutil.copytree(REPO / "scripts", self.tmp / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        (self.tmp / "tests").mkdir()
        shutil.copy2(REPO / "tests" / "test_progmem_assets_deflated.py", self.tmp / "tests")
        (self.tmp / "tests" / "fixtures").mkdir()           # the simulation fixture header is generated from this log
        shutil.copy2(REPO / "tests" / "fixtures" / "otgw_simulation.builtin.log", self.tmp / "tests" / "fixtures")
        shutil.copy2(REPO / "build.py", self.tmp / "build.py")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_check(self):
        w = self.ev.WorkspaceEvaluator(self.tmp)
        out = io.StringIO()
        with redirect_stdout(out):
            w.check_generated_headers_current()
        rows = [r for r in w.results if r.name == "generated headers current"]
        self.assertEqual(len(rows), 1, "the check must add exactly one result, on pass and on fail\n" + out.getvalue())
        return rows[0]

    def test_1_dev_copy_passes(self):
        r = self.run_check()
        self.assertEqual(r.status, "PASS", r.message)

    def test_2_help_edited_without_regenerate_fails(self):
        h = self.tmp / "src" / "OTGW-firmware" / "settingsHelp.h"
        src = h.read_text(encoding="utf-8")
        i = src.find('"')                                 # change one character of help text inside the JSON
        j = src.find('"', src.find(":", i) + 1)
        self.assertGreater(j, 0)
        h.write_text(src[:j + 1] + "Stale " + src[j + 1:], encoding="utf-8")
        r = self.run_check()
        self.assertEqual(r.status, "FAIL", r.message)
        self.assertIn("settingsHelpGz.h", r.message + r.details)

    def test_3_quick_gate_calls_it(self):
        import inspect
        body = inspect.getsource(self.ev.WorkspaceEvaluator.evaluate_all)
        quick_part = body.split("if not quick:")[0]
        self.assertIn("self.check_generated_headers_current()", quick_part)


if __name__ == "__main__":
    unittest.main(verbosity=2)
