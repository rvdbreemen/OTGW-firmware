"""TASK-3538: scripts/run_tests.py counts skipped TESTS (not only files that ran zero tests) and prints a loud
block for the ones skipped for lack of a host C++ compiler; evaluate.py --quick states the same fact.

The runner is copied into a throwaway tree next to fixture tests, so nothing of the real suite runs.
Run: python tests/test_run_tests_skip_report.py
RED against the old runner: OTGW_RUN_TESTS_SCRIPT=<copy of the runner before TASK-3538> python tests/test_run_tests_skip_report.py
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
RUNNER = os.environ.get("OTGW_RUN_TESTS_SCRIPT") or str(REPO_ROOT / "scripts" / "run_tests.py")

FIX_CXX = '''import unittest

class T(unittest.TestCase):
    def test_needs_compiler(self):
        raise unittest.SkipTest("no host C++ compiler")
    def test_plain(self):
        self.assertTrue(True)

if __name__ == "__main__":
    unittest.main()
'''
FIX_OTHER = '''import unittest

class T(unittest.TestCase):
    def test_needs_network(self):
        raise unittest.SkipTest("needs a network")

if __name__ == "__main__":
    unittest.main()
'''
FIX_PASS = '''import unittest

class T(unittest.TestCase):
    def test_ok(self):
        self.assertTrue(True)

if __name__ == "__main__":
    unittest.main()
'''


def make_tree(root, files):
    scripts = Path(root) / "scripts"
    scripts.mkdir(parents=True)
    shutil.copy(RUNNER, scripts / "run_tests.py")
    # The throwaway tree has no submodules; a stub keeps the runner's start-up check out of the way.
    (scripts / "submodule_check.py").write_text(
        "BUILD = None\nSUBMODULES = {'other-projects': None}\ndef check(*a, **k):\n    return None\n", encoding="utf-8")
    if (REPO_ROOT / "scripts" / "skiplog").is_dir() and "OTGW_RUN_TESTS_SCRIPT" not in os.environ:
        shutil.copytree(REPO_ROOT / "scripts" / "skiplog", scripts / "skiplog")
    tests = Path(root) / "tests"
    tests.mkdir()
    for name, text in files.items():
        (tests / name).write_text(text, encoding="utf-8")


def run(root, *args, env=None):
    e = dict(os.environ)
    e.pop("OTGW_REQUIRE_CXX", None)
    e.update(env or {})
    return subprocess.run([sys.executable, str(Path(root) / "scripts" / "run_tests.py"), "-j", "2",
                           "--no-host", *args], cwd=root, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=e, stdin=subprocess.DEVNULL)


class SkipReport(unittest.TestCase):
    def tree(self, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        make_tree(tmp.name, files)
        return tmp.name

    def test_per_test_skips_are_counted_not_only_empty_files(self):
        r = run(self.tree({"test_fx_cxx.py": FIX_CXX, "test_fx_other.py": FIX_OTHER, "test_fx_pass.py": FIX_PASS}))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("skipped tests: 2", r.stdout)

    def test_compiler_skips_get_a_loud_block_naming_the_file(self):
        r = run(self.tree({"test_fx_cxx.py": FIX_CXX, "test_fx_other.py": FIX_OTHER, "test_fx_pass.py": FIX_PASS}))
        self.assertIn("!! HOST C++ TESTS SKIPPED: 1 tests in 1 files", r.stdout)
        self.assertIn("!!   tests/test_fx_cxx.py  (1)", r.stdout)
        self.assertNotIn("!!   tests/test_fx_other.py", r.stdout)
        self.assertIn("test-runner.md", r.stdout)

    def test_every_file_is_named_however_many_there_are(self):
        """AC1 asks for every test file. Until 2026-12-22 the list stopped at 60 with '(+N more files)'."""
        spec = importlib.util.spec_from_file_location("run_tests_under_test", RUNNER)
        mod = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        try:
            spec.loader.exec_module(mod)
        finally:
            sys.path.pop(0)
        names = [f"tests/test_fx_{i:03d}.py" for i in range(75)]
        lines, rc = mod.skip_report({n: ["no host C++ compiler"] for n in names}, False, str)
        self.assertEqual(rc, 0)
        self.assertIn("75 tests in 75 files", "\n".join(lines))
        self.assertEqual([ln.split()[1] for ln in lines if ln.startswith("!!   tests/")], names)
        self.assertNotIn("more files", "\n".join(lines))

    def test_it_is_never_silent_when_nothing_was_skipped(self):
        r = run(self.tree({"test_fx_pass.py": FIX_PASS}))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("host C++ tests: 0 skipped for lack of a compiler", r.stdout)
        self.assertNotIn("!! HOST C++", r.stdout)

    def test_require_cxx_fails_the_run(self):
        t = self.tree({"test_fx_cxx.py": FIX_CXX})
        r = run(t, "--require-cxx")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("FAIL: --require-cxx given and 1 tests were skipped for lack of a compiler", r.stdout)

    def test_require_cxx_from_the_environment(self):
        r = run(self.tree({"test_fx_cxx.py": FIX_CXX}), env={"OTGW_REQUIRE_CXX": "1"})
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_require_cxx_does_not_fail_other_skips(self):
        r = run(self.tree({"test_fx_other.py": FIX_OTHER, "test_fx_pass.py": FIX_PASS}), "--require-cxx")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_a_failing_test_still_fails_the_run(self):
        bad = FIX_PASS.replace("assertTrue(True)", "assertTrue(False)")
        r = run(self.tree({"test_fx_bad.py": bad, "test_fx_cxx.py": FIX_CXX}))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("FAILED", r.stdout)


class EvaluateInfoLine(unittest.TestCase):
    def line(self, which_result):
        sys.path.insert(0, str(REPO_ROOT))
        try:
            import evaluate
        finally:
            sys.path.pop(0)
        ev = evaluate.WorkspaceEvaluator(REPO_ROOT)
        out = []
        with mock.patch.object(evaluate.shutil, "which", return_value=which_result), \
             mock.patch("builtins.print", side_effect=lambda *a, **k: out.append(" ".join(map(str, a)))):
            ev.check_host_cxx_tests()
        return "\n".join(out)

    def test_states_when_no_compiler_is_in_path(self):
        text = self.line(None)
        self.assertIn("no g++ or clang++ in PATH", text)
        self.assertIn("SKIP", text)

    def test_states_when_a_compiler_is_in_path(self):
        text = self.line("C:/tools/g++.exe")
        self.assertIn("a compiler is in PATH", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
