"""TASK-4005: run_tests.py --changed runs no test when only docs changed.

The paths under docs/, backlog/ and the like are ignored in the selection. A change of only docs
therefore left nothing, and "nothing maps to a test" then started all 795 test files. These cases run
the REAL main() of scripts/run_tests.py on a small git repository of their own, with one fixture test
that leaves a file behind when it runs.
"""
import contextlib
import importlib.util
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import submodule_check  # noqa: E402

spec = importlib.util.spec_from_file_location("run_tests_under_test", SCRIPTS / "run_tests.py")
run_tests = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_tests)

FIXTURE = '''import pathlib, unittest
class T(unittest.TestCase):
    def test_ran(self):
        pathlib.Path(__file__).with_name("ran.log").write_text("ran")
unittest.main()
'''


class ChangedDocsOnly(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.git("init", "-q")
        self.write("tests/test_fixture_zebra.py", FIXTURE)
        self.write(".gitignore", "ran.log\n")
        self.git("add", ".")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
                 "commit", "-q", "-m", "base")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def write(self, rel, text="x\n"):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def run_main(self, *extra):
        """Return (exit code, output, did the fixture test run)."""
        out = io.StringIO()
        argv = ["run_tests.py", "--changed", "HEAD", "--tests-dir", str(self.root / "tests"), *extra]
        with mock.patch.object(run_tests, "ROOT", self.root), mock.patch.object(sys, "argv", argv), \
                mock.patch.object(submodule_check, "check"), contextlib.redirect_stdout(out):
            rc = run_tests.main()
        return rc, out.getvalue(), (self.root / "tests" / "ran.log").exists()

    def test_docs_only_runs_nothing_and_says_so(self):
        self.write("docs/guides/a.md")
        self.write("docs/shot.png")
        self.write("backlog/tasks/task-1 - x.md")
        self.write("README.md")
        rc, out, ran = self.run_main()
        self.assertFalse(ran, out)
        self.assertEqual(rc, 0)
        self.assertIn("only docs changed (4 files): no tests run", out)
        self.assertIn("pr-checklist.md", out)

    def test_docs_only_lists_nothing(self):
        self.write("docs/a.md")
        _, out, _ = self.run_main("--list")
        self.assertIn("0 files selected", out)

    def test_docs_name_with_an_accent_is_docs(self):
        self.write("backlog/tasks/task-2 - Andr\u00e9.md")
        _, out, ran = self.run_main()
        self.assertFalse(ran, out)

    def test_script_on_an_ignored_path_is_not_docs(self):
        for rel in (".claude/hooks/guard.py", ".claude/settings.json", "docs/evidence/shots.mjs"):
            with self.subTest(rel):
                self.write(rel)
                _, out, _ = self.run_main("--list")
                self.assertIn("1 files selected", out)
                (self.root / rel).unlink()

    def test_docs_and_code_run_the_test(self):
        self.write("docs/a.md")
        self.write("src/unrelated.ino")
        _, out, ran = self.run_main()
        self.assertTrue(ran, out)

    def test_no_change_at_all_still_runs_everything(self):
        _, out, ran = self.run_main()
        self.assertTrue(ran, out)


if __name__ == "__main__":
    unittest.main()
