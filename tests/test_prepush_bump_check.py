"""The pre-push hook refuses a pushed firmware commit without its own _VERSION_PRERELEASE bump (TASK-3306).

Runs the REAL .githooks/pre-push (and .githooks/pre-commit for the rejection text) in a scratch repo with
the real scripts copied in. PREPUSH_HOOK=<path> runs another copy of pre-push (used to show red on the hook
from before TASK-3306); PRECOMMIT_HOOK=<path> does the same for pre-commit.
Run: python tests/test_prepush_bump_check.py
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREPUSH = Path(os.environ.get("PREPUSH_HOOK") or ROOT / ".githooks" / "pre-push")
PRECOMMIT = Path(os.environ.get("PRECOMMIT_HOOK") or ROOT / ".githooks" / "pre-commit")
ZERO = "0" * 40
VERSION_H = "src/OTGW-firmware/version.h"


class Repo:
    def __init__(self, d):
        self.d = d
        self.n = 0
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.invalid")
        self.git("config", "user.name", "t")
        self.git("config", "commit.gpgsign", "false")
        (Path(d) / "scripts").mkdir()
        for s in ("check_prerelease_bump.py", "check_backlog_task_ids.py"):
            shutil.copy(ROOT / "scripts" / s, Path(d) / "scripts" / s)
        Path(d, ".git", "info", "exclude").write_text("scripts/\n", encoding="utf-8")
        self.write(VERSION_H, '#define _VERSION_PRERELEASE beta.1\n')
        self.write("README.md", "x\n")
        self.commit("base")

    def git(self, *args, env=None):
        r = subprocess.run(["git", *args], cwd=self.d, capture_output=True, text=True, env=env)
        if r.returncode != 0:
            raise RuntimeError(r.stderr)
        return r.stdout.strip()

    def write(self, path, text):
        p = Path(self.d, path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def bump(self):
        self.n += 1
        self.write(VERSION_H, f'#define _VERSION_PRERELEASE beta.{self.n + 1}\n')

    def commit(self, msg, *files):
        for f in files:
            self.write(f, f"{msg}\n")
        self.git("add", "-A")
        self.git("-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", msg)
        return self.git("rev-parse", "HEAD")

    def set_origin_dev(self, sha):
        self.git("update-ref", "refs/remotes/origin/dev", sha)

    def push(self, lines, extra_env=None):
        env = dict(os.environ)
        env.pop("OTGW_BUMP_HOOK_DISABLE", None)
        env.pop("OTGW_TASKID_HOOK_DISABLE", None)
        env.update(extra_env or {})
        stdin = "".join(f"{l} {s} {r} {o}\n" for l, s, r, o in lines)
        return subprocess.run(["sh", PREPUSH.as_posix(), "origin", "x"], cwd=self.d, input=stdin,
                              capture_output=True, text=True, env=env)


class PrePushBump(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = Repo(self.tmp.name)
        self.base = self.r.git("rev-parse", "HEAD")
        self.r.set_origin_dev(self.base)

    def tearDown(self):
        self.tmp.cleanup()

    def push_dev(self, tip, old=None, **kw):
        return self.r.push([("refs/heads/dev", tip, "refs/heads/dev", old or self.base)], **kw)

    def test_src_commit_without_bump_is_refused_and_named(self):
        c = self.r.commit("ui tweak", "src/OTGW-firmware/data/v2.css")
        res = self.push_dev(c)
        self.assertEqual(res.returncode, 1, res.stderr)
        self.assertIn(c[:7], res.stderr)
        self.assertIn("src/OTGW-firmware/data/v2.css", res.stderr)

    def test_library_commit_without_bump_is_refused(self):
        c = self.r.commit("lib fix", "src/libraries/Foo/foo.cpp")
        self.assertEqual(self.push_dev(c).returncode, 1)

    def test_src_commit_with_own_bump_passes(self):
        self.r.bump()
        c = self.r.commit("fix with bump", "src/OTGW-firmware/OTGW-Core.ino")
        res = self.push_dev(c)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_bump_in_a_later_commit_does_not_cover_an_earlier_one(self):
        a = self.r.commit("no bump", "src/OTGW-firmware/a.ino")
        self.r.bump()
        b = self.r.commit("bump", "src/OTGW-firmware/b.ino")
        res = self.push_dev(b)
        self.assertEqual(res.returncode, 1, res.stderr)
        self.assertIn(a[:7], res.stderr)
        self.assertNotIn(b[:7], res.stderr)

    def test_docs_only_push_passes(self):
        c = self.r.commit("docs", "docs/guide.md", "backlog/tasks/task-1 - x.md")
        self.assertEqual(self.push_dev(c).returncode, 0)

    def test_non_src_push_passes(self):
        c = self.r.commit("tools", "scripts/tool.py", "tests/test_x.py", ".githooks/README.md")
        self.assertEqual(self.push_dev(c).returncode, 0)

    def test_version_files_alone_do_not_trigger(self):
        self.r.write("src/OTGW-firmware/data/version.hash", "abc\n")
        c = self.r.commit("hash only")
        self.assertEqual(self.push_dev(c).returncode, 0)

    def test_deletion_only_does_not_trigger(self):
        self.r.bump()
        self.r.commit("add with bump", "src/OTGW-firmware/old.ino")
        self.r.set_origin_dev(self.r.git("rev-parse", "HEAD"))
        old = self.r.git("rev-parse", "HEAD")
        self.r.git("rm", "-q", "src/OTGW-firmware/old.ino")
        c = self.r.commit("remove")
        self.assertEqual(self.push_dev(c, old=old).returncode, 0)

    def test_commits_already_on_origin_dev_do_not_block_a_rebased_lane(self):
        lane_old = self.r.commit("lane start", "docs/a.md")
        self.r.git("checkout", "-q", "-b", "devline", self.base)
        bad = self.r.commit("bumpless on dev", "src/OTGW-firmware/x.ino")
        self.r.set_origin_dev(bad)
        self.r.bump()
        lane_new = self.r.commit("lane work with bump", "src/OTGW-firmware/y.ino")
        res = self.r.push([("refs/heads/lane-x", lane_new, "refs/heads/lane-x", lane_old)])
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_release_tags_and_deletes_are_not_checked(self):
        c = self.r.commit("production build", "src/OTGW-firmware/x.ino")
        for remote in ("refs/heads/release/2.x", "refs/heads/release/1.x", "refs/tags/v2.0.0"):
            res = self.r.push([(remote, c, remote, self.base)])
            self.assertEqual(res.returncode, 0, f"{remote}: {res.stderr}")
        res = self.r.push([("(delete)", ZERO, "refs/heads/lane-x", self.base)])
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_new_branch_is_checked_against_origin_dev(self):
        c = self.r.commit("no bump", "src/OTGW-firmware/x.ino")
        res = self.r.push([("refs/heads/lane-y", c, "refs/heads/lane-y", ZERO)])
        self.assertEqual(res.returncode, 1, res.stderr)

    def test_merge_commit_is_skipped_but_its_parents_are_checked(self):
        self.r.bump()
        side = self.r.commit("side with bump", "src/OTGW-firmware/s.ino")
        self.r.git("checkout", "-q", "-b", "other", self.base)
        self.r.commit("docs", "docs/d.md")
        self.r.git("-c", "core.hooksPath=/dev/null", "merge", "-q", "--no-ff", "-m", "merge", side)
        m = self.r.git("rev-parse", "HEAD")
        self.assertEqual(self.push_dev(m).returncode, 0)

    def test_maintainer_variable_still_skips_the_check(self):
        c = self.r.commit("no bump", "src/OTGW-firmware/x.ino")
        res = self.push_dev(c, extra_env={"OTGW_BUMP_HOOK_DISABLE": "1"})
        self.assertEqual(res.returncode, 0, res.stderr)


class PreCommitText(unittest.TestCase):
    def run_commit(self, extra_env=None):
        with tempfile.TemporaryDirectory() as d:
            r = Repo(d)
            r.write("src/OTGW-firmware/x.ino", "y\n")
            r.git("add", "-A")
            env = dict(os.environ, ADR_KIT_HOOK_DISABLE="1", OTGW_TASKID_HOOK_DISABLE="1")
            env.pop("OTGW_BUMP_HOOK_DISABLE", None)
            env.update(extra_env or {})
            return subprocess.run(["sh", "-c", 'exec bash "$0"', PRECOMMIT.as_posix()], cwd=d, capture_output=True, text=True, env=env)

    def test_rejection_does_not_name_the_bypass_variable(self):
        res = self.run_commit()
        self.assertEqual(res.returncode, 1, res.stderr)
        self.assertIn("does not bump _VERSION_PRERELEASE", res.stderr)
        self.assertNotIn("OTGW_BUMP_HOOK_DISABLE", res.stderr)

    def test_variable_still_skips_the_bump_check(self):
        res = self.run_commit({"OTGW_BUMP_HOOK_DISABLE": "1"})
        self.assertNotIn("does not bump _VERSION_PRERELEASE", res.stderr)


if __name__ == "__main__":
    unittest.main()
