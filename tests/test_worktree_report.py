#!/usr/bin/env python3
"""TASK-3684: scripts/worktree_report.py on a real temporary repository.   python tests/test_worktree_report.py"""
import importlib.util
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("wr", REPO / "scripts" / "worktree_report.py")
W = importlib.util.module_from_spec(spec)
spec.loader.exec_module(W)


class WorktreeReport(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.main = self.tmp / "main"
        self.git(self.tmp, "init", "-q", "-b", "dev", str(self.main))
        self.commit(self.main, "a.txt", "a")

    def git(self, cwd, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(cwd), *a], check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, cwd, name, text):
        (cwd / name).write_text(text)
        self.git(cwd, "add", name)
        self.git(cwd, "commit", "-qm", name + text)

    def lane(self, name, detach=False):
        self.git(self.main, "worktree", "add", "-q", *(["--detach"] if detach else ["-b", name]), str(self.tmp / name))
        return self.tmp / name

    def report(self, *a):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            rc = W.main(["--ref", "dev", "--json", *a], root=self.main)
        return rc, {Path(r["path"]).name: r for r in json.loads(out.getvalue() or "[]")}

    def test_every_kind_gets_its_verdict(self):
        merged, rebased, ahead, dirty, untracked, gone = (self.lane(n) for n in ("merged", "rebased", "ahead", "dirty", "untracked", "gone"))
        detached = self.lane("detached", detach=True)
        self.commit(merged, "m.txt", "m")
        self.git(self.main, "merge", "-q", "--ff-only", "merged")
        self.commit(rebased, "r.txt", "r")
        self.git(self.main, "cherry-pick", "rebased")          # another commit id, the same patch
        self.commit(ahead, "h.txt", "h")
        (dirty / "a.txt").write_text("changed")
        (untracked / "new.txt").write_text("n")
        self.commit(detached, "d.txt", "d")
        shutil.rmtree(gone)
        before = self.git(self.main, "worktree", "list")
        rc, rows = self.report()
        self.assertEqual(rc, 0)
        self.assertEqual({k: v["verdict"] for k, v in rows.items()},
                         {"main": "main", "merged": "landed", "rebased": "landed", "ahead": "open work", "dirty": "open work",
                          "untracked": "open work", "detached": "open work", "gone": "unclear"})
        self.assertEqual(sorted(self.report("--landed")[1]), ["merged", "rebased"])
        self.assertEqual(self.git(self.main, "worktree", "list"), before, "the report removes nothing")

    def test_a_missing_ref_is_said(self):
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(W.main(["--ref", "origin/dev"], root=self.main), 2)
        self.assertIn("git fetch", err.getvalue())


if __name__ == "__main__":
    unittest.main()
