#!/usr/bin/env python3
"""TASK-3671: scripts/check_rule_change.py on a temporary repository.   python tests/test_rule_change.py"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "check_rule_change.py"
CORE = "head\n<!-- AGENT-CORE START -->\nrule one\n<!-- AGENT-CORE END -->\ntail\n"


class RuleChange(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.r = Path(tmp.name)
        self.git("init", "-q")
        for f, t in (("CLAUDE.md", CORE), (".claude/rules/a.md", "a\n"), (".githooks/pre-push", "#\n"), (".githooks/README.md", "r\n"),
                     ("docs/process/directive-changelog.md", "| Date | Directive | Lives in |\n|---|---|---|\n")):
            self.put(f, t)
        self.git("commit", "-qm", "base")

    def git(self, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=self.r, check=True, capture_output=True, text=True)

    def put(self, f, text):
        (self.r / f).parent.mkdir(parents=True, exist_ok=True)
        (self.r / f).write_text(text)
        self.git("add", "-A")

    def run_check(self, msg, *extra):
        (self.r / ".git" / "MSG").write_text(msg)
        p = subprocess.run([sys.executable, str(SCRIPT), str(self.r / ".git" / "MSG"), "--root", str(self.r), *extra], capture_output=True, text=True)
        return p.returncode, p.stderr

    def test_no_task_is_not_enough(self):
        for f, t in (("CLAUDE.md", CORE.replace("one", "two")), (".claude/rules/a.md", "b\n"), (".githooks/pre-push", "# x\n")):
            with self.subTest(f=f):
                self.git("reset", "-q", "--hard")
                self.put(f, t)
                rc, err = self.run_check("docs: x [no-task]\n# TASK-1 in a comment\n", "--mode", "refuse")
                self.assertEqual(rc, 1, err)
                self.assertIn(f, err)
                self.assertEqual(self.run_check("docs: x [no-task]\n")[0], 0, "a warning lets the commit pass")

    def test_a_task_or_a_changelog_row_is_enough(self):
        self.put("CLAUDE.md", CORE.replace("one", "two"))
        self.assertEqual(self.run_check("docs: x (TASK-12)\n", "--mode", "refuse"), (0, ""))
        self.put("docs/process/directive-changelog.md", "| Date | Directive | Lives in |\n|---|---|---|\n| 2026-12-22 | two | here |\n")
        self.assertEqual(self.run_check("docs: x [no-task]\n", "--mode", "refuse"), (0, ""))

    def test_other_changes_are_not_looked_at(self):
        self.put("CLAUDE.md", CORE.replace("tail", "other tail"))
        self.put(".githooks/README.md", "r2\n")
        self.put("src.txt", "x\n")
        self.assertEqual(self.run_check("docs: x [no-task]\n", "--mode", "refuse"), (0, ""))


if __name__ == "__main__":
    unittest.main()
