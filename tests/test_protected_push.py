#!/usr/bin/env python3
"""TASK-3670: the real .githooks/pre-push refuses a push to a release branch and a force-push or delete of a release line.

    python tests/test_protected_push.py
    OTGW_PREPUSH_HOOK=<old hook> python tests/test_protected_push.py     # red on a hook without the check
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOOK = Path(os.environ.get("OTGW_PREPUSH_HOOK", REPO / ".githooks" / "pre-push"))


class ProtectedPush(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        self.repo = Path(tmp) / "r"
        subprocess.run(["git", "init", "-q", "--bare", str(Path(tmp) / "o.git")], check=True)
        subprocess.run(["git", "init", "-q", "-b", "dev", str(self.repo)], check=True)
        self.git("remote", "add", "origin", str(Path(tmp) / "o.git"))
        (self.repo / "scripts").mkdir()
        shutil.copy(REPO / "scripts" / "check_protected_push.py", self.repo / "scripts")
        self.commit("one")
        self.git("push", "-q", "origin", "dev", "dev:release/1.x", "dev:otgw-1.x.x", "dev:release/2.x", "dev:lane/x")
        (self.repo / "hooks").mkdir()
        shutil.copy(HOOK, self.repo / "hooks" / "pre-push")
        (self.repo / "hooks" / "pre-push").chmod(0o755)
        self.git("config", "core.hooksPath", str(self.repo / "hooks"))

    def git(self, *a, ok=True, **env):
        e = {k: v for k, v in os.environ.items() if k != "OTGW_HARDSTOP_OK"}
        p = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=self.repo, capture_output=True, text=True, env={**e, **env})
        if ok:
            self.assertEqual(p.returncode, 0, p.stderr)
        return p

    def commit(self, text):
        (self.repo / "f.txt").write_text(text)
        self.git("add", "-A")
        self.git("commit", "-qm", text)

    def refused(self, *push):
        p = self.git("push", "origin", *push, ok=False)
        self.assertNotEqual(p.returncode, 0, p.stderr)
        self.assertIn("[hard-stop] push refused", p.stderr)

    def test_a_release_branch_is_refused_also_as_a_fast_forward(self):
        self.commit("two")
        self.refused("dev:release/1.x")
        self.refused("dev:release/2.x")

    def test_a_force_push_is_refused_on_every_line(self):
        self.git("commit", "-q", "--amend", "-m", "rewritten")
        for ref in ("dev", "otgw-1.x.x", "release/1.x", "release/2.x"):
            with self.subTest(ref=ref):
                self.refused("--force", f"dev:{ref}")

    def test_a_delete_of_a_line_is_refused(self):
        self.refused("--delete", "otgw-1.x.x")

    def test_normal_work_is_not_blocked(self):
        self.commit("two")
        self.git("push", "origin", "dev")
        self.git("commit", "-q", "--amend", "-m", "own lane rebased")
        self.git("push", "--force", "origin", "dev:lane/x")
        self.git("push", "origin", "--delete", "lane/x")
        self.git("tag", "v1")
        self.git("push", "origin", "v1")

    def test_his_words_let_one_push_through(self):
        self.commit("two")
        self.assertNotEqual(self.git("push", "origin", "dev:release/1.x", ok=False, OTGW_HARDSTOP_OK=" ").returncode, 0)
        p = self.git("push", "origin", "dev:release/1.x", OTGW_HARDSTOP_OK="ja, naar release/1.x")
        self.assertIn("ja, naar release/1.x", p.stderr)


if __name__ == "__main__":
    unittest.main()
