#!/usr/bin/env python3
"""TASK-3493 AC3: scripts/restack.py stages only the paths of the original commit, so a dirty gitlink stays unstaged.

Scratch repo with a gitlink `sub` (a nested repo, like the register submodule docs/sat/decisions) that is DIRTY: its
HEAD moved after the pointer was committed, so `git add -u` or `git add -A` would stage the new pointer. A commit `c`
on a side branch touches a.txt and adds b.txt; restack.py re-applies it on another base.

Green: the new commit holds exactly a.txt and b.txt, the gitlink is still modified and unstaged, exit 0.
Red (the old rs.py logic, a copy of the script with its staging line changed):
  M1 `git add -u` and the staged-set check kept: refused, exit 4, nothing committed (the second layer works alone);
  M2 `git add -u` and the check removed (what rs.py did): the commit carries the gitlink (the defect).
Also: a conflict exits 3 and names the file; `finish` after a hand resolution commits only the named paths.

Run: python tests/test_restack.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "restack.py"
ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.test", GIT_COMMITTER_NAME="t",
           GIT_COMMITTER_EMAIL="t@example.test", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
ADD_LINE = 'git("add", "-A", "--", *want)'
CHECK_LINE = "    if extra:\n"


def run(cwd, *cmd):
    return subprocess.run(list(cmd), cwd=cwd, env=ENV, capture_output=True, text=True, errors="replace")


def git(cwd, *args):
    r = run(cwd, "git", *args)
    assert r.returncode == 0, f"git {args}: {r.stderr}"
    return r.stdout.strip()


def write(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")


class Restack(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="restack-"))
        self.repo = self.tmp / "main"
        self.repo.mkdir()
        sub = self.repo / "sub"
        sub.mkdir()
        git(sub, "init", "-q")
        write(sub / "reg.txt", "1\n")
        git(sub, "add", "reg.txt")
        git(sub, "commit", "-q", "-m", "register 1")
        git(self.repo, "init", "-q")
        write(self.repo / "a.txt", "one\n")
        git(self.repo, "add", "a.txt", "sub")
        git(self.repo, "commit", "-q", "-m", "base")
        self.base = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "checkout", "-q", "-b", "side")
        write(self.repo / "a.txt", "one\ntwo\n")
        write(self.repo / "b.txt", "new\n")
        git(self.repo, "add", "a.txt", "b.txt")
        git(self.repo, "commit", "-q", "-m", "TASK-1: change a, add b")
        self.c = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "checkout", "-q", "--detach", self.base)
        write(self.repo / "other.txt", "x\n")
        git(self.repo, "add", "other.txt")
        git(self.repo, "commit", "-q", "-m", "other work")
        # dirty gitlink: the nested repo moves on after the pointer was committed
        write(sub / "reg.txt", "2\n")
        git(sub, "commit", "-q", "-a", "-m", "register 2")
        self.assertIn(" M sub", run(self.repo, "git", "status", "--porcelain").stdout)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def files_of(self, rev):
        return sorted(git(self.repo, "diff-tree", "--no-commit-id", "-r", "--name-only", rev).split())

    def script(self, name="restack.py", mutate=None):
        text = SCRIPT.read_text(encoding="utf-8")
        if mutate:
            text = mutate(text)
        p = self.tmp / name
        p.write_text(text, encoding="utf-8", newline="\n")
        return p

    def test_green_only_the_original_paths_are_staged(self):
        r = run(self.repo, sys.executable, str(SCRIPT), "pick", self.c)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.files_of("HEAD"), ["a.txt", "b.txt"])
        self.assertIn(" M sub", run(self.repo, "git", "status", "--porcelain").stdout)   # still dirty, still unstaged
        self.assertEqual(git(self.repo, "diff", "--cached", "--name-only"), "")
        self.assertEqual(git(self.repo, "log", "-1", "--format=%s"), "TASK-1: change a, add b")

    def test_m1_old_staging_with_the_check_is_refused(self):
        s = self.script("m1.py", lambda t: t.replace(ADD_LINE, 'git("add", "-u")'))
        self.assertIn('"-u"', s.read_text(encoding="utf-8"))
        before = git(self.repo, "rev-parse", "HEAD")
        r = run(self.repo, sys.executable, str(s), "pick", self.c)
        self.assertEqual(r.returncode, 4, r.stderr)
        self.assertIn("sub", r.stderr)
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), before)   # nothing committed

    def test_m2_old_rs_py_logic_commits_the_gitlink(self):
        def old(t):
            t = t.replace(ADD_LINE, 'git("add", "-u")')
            return t.replace(CHECK_LINE, "    if False:\n")
        s = self.script("m2.py", old)
        r = run(self.repo, sys.executable, str(s), "pick", self.c)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("sub", self.files_of("HEAD"))            # the defect: the register pointer rides along

    def test_conflict_exits_3_and_finish_commits_only_named_paths(self):
        write(self.repo / "a.txt", "one\nconflicting\n")
        git(self.repo, "add", "a.txt")
        git(self.repo, "commit", "-q", "-m", "conflicting edit of a")
        r = run(self.repo, sys.executable, str(SCRIPT), "pick", self.c)
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("a.txt", r.stderr)
        write(self.repo / "a.txt", "one\nconflicting\ntwo\n")   # resolved by hand
        r = run(self.repo, sys.executable, str(SCRIPT), "finish", self.c)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.files_of("HEAD"), ["a.txt", "b.txt"])
        self.assertIn(" M sub", run(self.repo, "git", "status", "--porcelain").stdout)

    def test_dry_run_stages_but_does_not_commit(self):
        before = git(self.repo, "rev-parse", "HEAD")
        r = run(self.repo, sys.executable, str(SCRIPT), "pick", "--dry-run", self.c)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), before)
        self.assertEqual(sorted(git(self.repo, "diff", "--cached", "--name-only").split()), ["a.txt", "b.txt"])

    def test_script_has_no_blanket_add(self):
        text = SCRIPT.read_text(encoding="utf-8")
        for bad in ('"add", "-u"', '"add", "."', '"add", "-A")', "git add -u"):
            self.assertNotIn(bad, text.replace("`git add -u`", "").replace("`git add -A`", ""), bad)


if __name__ == "__main__":
    unittest.main(verbosity=1)
