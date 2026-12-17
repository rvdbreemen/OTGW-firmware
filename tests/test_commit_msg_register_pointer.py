"""The commit-msg hook refuses a staged change of the private register pointer unless the subject says so (TASK-3493).

docs/sat/decisions is a submodule (the private SAT register). A blanket add stages its pointer when the checkout there
differs; the hook makes that visible. Runs the REAL .githooks/commit-msg in a scratch repo with a gitlink made by
`git update-index --cacheinfo`. COMMIT_MSG_HOOK=<path> runs another copy of the hook (old-versus-fix: the hook text from
before this change lets the pointer through).
Run: python tests/test_commit_msg_register_pointer.py
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK = Path(os.environ.get("COMMIT_MSG_HOOK") or ROOT / ".githooks" / "commit-msg")
OLD = "1" * 40
NEW = "2" * 40
GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"]


def git(d, *a):
    return subprocess.run(GIT + list(a), cwd=d, check=True, capture_output=True, text=True)


class RegisterPointerGuard(unittest.TestCase):
    def scratch(self, d, move_pointer):
        git(d, "init", "-q")
        git(d, "update-index", "--add", "--cacheinfo", "160000," + OLD + ",docs/sat/decisions")
        Path(d, "README").write_text("x")
        git(d, "add", "README")
        git(d, "commit", "-q", "-m", "base", "--no-verify")
        if move_pointer:
            git(d, "update-index", "--cacheinfo", "160000," + NEW + ",docs/sat/decisions")
        else:
            Path(d, "README").write_text("y")
            git(d, "add", "README")

    def run_hook(self, subject, move_pointer=True):
        with tempfile.TemporaryDirectory() as d:
            self.scratch(d, move_pointer)
            msg = Path(d, "MSG")
            msg.write_text(subject + "\n", encoding="utf-8")
            return subprocess.run(["sh", str(HOOK), str(msg)], cwd=d, capture_output=True, text=True)

    def test_pointer_change_with_an_ordinary_subject_is_refused_and_names_both_forms(self):
        r = self.run_hook("chore(housekeeping): close the finished tasks")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("docs(sat):", r.stderr)
        self.assertIn("register pointer", r.stderr)
        self.assertIn("git restore --staged docs/sat/decisions", r.stderr)
        self.assertNotIn("--no-verify", r.stderr, "the refusal must not teach the bypass")

    def test_pointer_change_with_a_docs_sat_subject_passes(self):
        r = self.run_hook("docs(sat): register pointer to the new entries [no-task]")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_pointer_change_with_the_words_register_pointer_passes(self):
        r = self.run_hook("chore(housekeeping): move the Register Pointer [no-task]")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_commit_without_a_pointer_change_passes(self):
        r = self.run_hook("chore(housekeeping): readme [no-task]", move_pointer=False)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
