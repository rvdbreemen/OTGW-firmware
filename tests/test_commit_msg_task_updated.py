"""The commit-msg hook requires the task markdown of the named task to be updated in the same commit (TASK-3972).

Runs the REAL .githooks/commit-msg in a scratch repo. COMMIT_MSG_HOOK=<path> runs another copy (old-versus-fix).
Run: python tests/test_commit_msg_task_updated.py
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK = Path(os.environ.get("COMMIT_MSG_HOOK") or ROOT / ".githooks" / "commit-msg")
GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"]


def _repo():
    d = tempfile.mkdtemp()
    subprocess.run(GIT + ["init", "-q"], cwd=d, check=True)
    (Path(d) / "backlog" / "tasks").mkdir(parents=True)
    (Path(d) / "docs").mkdir()
    (Path(d) / "backlog" / "tasks" / "task-123 - Test.md").write_text("status: In Progress\n", encoding="utf-8")
    (Path(d) / "backlog" / "tasks" / "task-124 - Other.md").write_text("status: In Progress\n", encoding="utf-8")
    subprocess.run(GIT + ["add", "."], cwd=d, check=True)
    subprocess.run(GIT + ["commit", "-q", "-m", "base"], cwd=d, check=True)
    return d


def _stage_code(d):
    (Path(d) / "docs" / "x.md").write_text("x\n", encoding="utf-8")
    subprocess.run(GIT + ["add", "docs/x.md"], cwd=d, check=True)


def _run(d, message):
    msg = Path(d, "MSG")
    msg.write_text(message, encoding="utf-8")
    return subprocess.run(["sh", str(HOOK), str(msg)], cwd=d, capture_output=True, text=True)


class TaskMustBeUpdatedInSameCommit(unittest.TestCase):
    def test_subject_task_without_task_update_is_blocked(self):
        d = _repo()
        _stage_code(d)
        r = _run(d, "fix: thing (TASK-123)\n")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("not updated in this commit", r.stderr)
        self.assertIn("TASK-123", r.stderr)

    def test_subject_task_with_updated_task_md_passes(self):
        d = _repo()
        _stage_code(d)
        p = Path(d) / "backlog" / "tasks" / "task-123 - Test.md"
        p.write_text("status: In Progress\nnote: updated\n", encoding="utf-8")
        subprocess.run(GIT + ["add", str(p)], cwd=d, check=True)
        r = _run(d, "fix: thing (TASK-123)\n")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_body_only_task_without_task_update_is_blocked(self):
        d = _repo()
        _stage_code(d)
        r = _run(d, "fix: thing\n\nRefs TASK-124\n")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("body TASK-NNN", r.stderr)

    def test_body_only_task_with_some_task_update_passes(self):
        d = _repo()
        _stage_code(d)
        p = Path(d) / "backlog" / "tasks" / "task-124 - Other.md"
        p.write_text("status: In Progress\nnote: updated\n", encoding="utf-8")
        subprocess.run(GIT + ["add", str(p)], cwd=d, check=True)
        r = _run(d, "fix: thing\n\nRefs TASK-124\n")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_exemptions_still_pass_without_task_update(self):
        d = _repo()
        _stage_code(d)
        r = _run(d, "chore(housekeeping): tidy (TASK-123)\n")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_no_task_tag_still_passes(self):
        d = _repo()
        _stage_code(d)
        r = _run(d, "docs: x [no-task] (TASK-123)\n")
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
