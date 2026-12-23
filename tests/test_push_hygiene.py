#!/usr/bin/env python3
"""TASK-3460: scripts/check_push_hygiene.py and the gitlink guard of .githooks/pre-commit.

Every check goes red on a synthetic commit that carries the defect and green on a clean commit. The red
case for the gitlink check has the shape of e7a5b55d0 (a stray docs/sat/decisions pointer in a commit
about something else). The tests run the real script and the real hook in a throw-away git repository.

Run: python tests/test_push_hygiene.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
# OTGW_HYGIENE_SCRIPT / OTGW_HYGIENE_HOOK point the tests at a mutated copy (the red proof of each check)
SCRIPT = Path(os.environ.get("OTGW_HYGIENE_SCRIPT", REPO / "scripts" / "check_push_hygiene.py"))
BUMP = REPO / "scripts" / "check_prerelease_bump.py"
HOOK = Path(os.environ.get("OTGW_HYGIENE_HOOK", REPO / ".githooks" / "pre-commit"))
FAKE_SHA = "1234567890abcdef1234567890abcdef12345678"
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid", "PYTHONIOENCODING": "utf-8"}
ENV.pop("OTGW_GITLINK_ALLOW", None)


def git(root, *args, env=None, check=True):
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env or ENV)
    if check and r.returncode != 0:
        raise AssertionError("git %s failed: %s%s" % (" ".join(args), r.stdout, r.stderr))
    return r


class Repo:
    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        git(self.root, "init", "-q", "-b", "dev")
        git(self.root, "config", "core.autocrlf", "false")
        (self.root / "scripts").mkdir()
        shutil.copy(SCRIPT, self.root / "scripts" / "check_push_hygiene.py")
        shutil.copy(BUMP, self.root / "scripts" / "check_prerelease_bump.py")
        shutil.copy(REPO / "scripts" / "check_push_gate.py", self.root / "scripts" / "check_push_gate.py")
        (self.root / "README.md").write_text("start\n", encoding="utf-8")
        (self.root / "src" / "OTGW-firmware").mkdir(parents=True)
        (self.root / "src" / "OTGW-firmware" / "version.h").write_text(
            "#define _VERSION_PRERELEASE beta.1\n", encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "base")
        self.base = git(self.root, "rev-parse", "HEAD").stdout.strip()

    def commit_file(self, rel, text, msg="change"):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        git(self.root, "add", rel)
        git(self.root, "commit", "-q", "-m", msg)

    def add_gitlink(self, path):
        git(self.root, "update-index", "--add", "--cacheinfo", "160000,%s,%s" % (FAKE_SHA, path))

    def check(self):
        r = subprocess.run([sys.executable, str(self.root / "scripts" / "check_push_hygiene.py"),
                            "--root", str(self.root), "--range", self.base + "..HEAD"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=ENV)
        return r.returncode, r.stdout + r.stderr


class RangeChecks(unittest.TestCase):
    def setUp(self):
        self.r = Repo()
        self.addCleanup(self.r.tmp.cleanup)

    def red(self, needle):
        rc, out = self.r.check()
        self.assertEqual(rc, 1, out)
        self.assertIn(needle, out)

    def test_green_clean_commit(self):
        self.r.commit_file("docs/a.md", "plain text, a colon: and a hyphen-minus - only\n")
        rc, out = self.r.check()
        self.assertEqual(rc, 0, out)

    def test_red_em_dash_and_en_dash(self):
        self.r.commit_file("docs/a.md", "a — b\n")
        self.red("dash")
        self.r.commit_file("docs/b.md", "c – d\n")
        rc, out = self.r.check()
        self.assertEqual(out.count("dash "), 2, out)

    def test_dash_exemptions_documented(self):
        # the web UI data file is a firmware path: the same commit carries its bump
        (self.r.root / "src" / "OTGW-firmware" / "data").mkdir()
        (self.r.root / "src" / "OTGW-firmware" / "data" / "v2.js").write_text("x = 'v—';\n", encoding="utf-8")
        (self.r.root / "src" / "OTGW-firmware" / "version.h").write_text(
            "#define _VERSION_PRERELEASE beta.2\n", encoding="utf-8")
        git(self.r.root, "add", "-A")
        git(self.r.root, "commit", "-q", "-m", "ui glyph with its bump")
        self.r.commit_file("tests/t.mjs", "// v—\n")
        self.r.commit_file("docs/adr/ADR-1.md", "- [x] OQ1 (Robert): is it so? — **Answered 2026-12-16**: yes\n")
        rc, out = self.r.check()
        self.assertEqual(rc, 0, out)

    def test_red_unit_id(self):
        self.r.commit_file("docs/a.md", "unit otgw-" + "0123456789ab reported\n")
        self.red("unit-id")

    def test_unit_id_new_form_is_fine(self):
        self.r.commit_file("docs/a.md", "unit abcdef2345 reported, otgw-dev is a session name\n")
        rc, out = self.r.check()
        self.assertEqual(rc, 0, out)

    def test_red_ipv4_outside_fixtures(self):
        self.r.commit_file("docs/a.md", "bench at 192.168.88.99 today\n")
        self.red("ipv4")

    def test_generated_wolf_files_may_hold_a_dash(self):
        # the OpenWolf hooks write these lines; check_push_gate.py (the local gate) allows them, so CI must too
        self.r.commit_file(".wolf/anatomy.md", "- `a.py` \u2014 what it does\n")
        rc, out = self.r.check()
        self.assertEqual(rc, 0, out)

    def test_wolf_files_are_still_checked_for_private_data(self):
        self.r.commit_file(".wolf/anatomy.md", "unit otgw-" + "0123456789ab at 192.168." + "88.99\n")
        self.red("unit-id")
        self.red("ipv4")

    def test_ci_and_the_local_gate_share_the_exceptions(self):
        # i18n/ is another entry of the ALLOW table; a path that is not in it stays red
        self.r.commit_file("i18n/nl.json", "10\u201320, mask 10.0." + "0.1\n")
        rc, out = self.r.check()
        self.assertEqual(rc, 0, out)
        self.r.commit_file("docs/a.md", "10\u201320\n")
        self.red("dash")

    def test_ipv4_neutral_and_fixture_paths_are_fine(self):
        self.r.commit_file("docs/a.md", "loopback 127.0.0.1, any 0.0.0.0, mask 255.255.255.0, doc 203.0.113.9, "
                           "softap 192.168.4.1, dns 1.1.1.1, version 1.2.3.456\n")
        self.r.commit_file("tests/fixtures/x.json", '{"ip": "192.168.88.99"}\n')
        rc, out = self.r.check()
        self.assertEqual(rc, 0, out)

    def test_the_gate_address_exception_covers_test_host(self):
        # 192.168.1.x built at run time: the same rule as check_push_gate.py (test_address_ok)
        self.r.commit_file("test/host/a.cpp", "// setServer(%s, 1883)\n" % ("192.168." + "1.10"))
        rc, out = self.r.check()
        self.assertEqual(rc, 0, out)

    def test_red_other_address_in_test_host(self):
        self.r.commit_file("test/host/a.cpp", "// broker %s\n" % ("192.168." + "1.234"))
        self.red("ipv4")

    def test_red_gitlink_in_a_script_commit_like_e7a5b55d0(self):
        self.r.add_gitlink("docs/sat/decisions")
        self.r.commit_file("scripts/helper.py", "print('x')\n", msg="Telemetry: a helper script (TASK-1)")
        self.red("gitlink")

    def test_red_gitlink_other_path(self):
        self.r.add_gitlink("other-projects")
        git(self.r.root, "commit", "-q", "-m", "docs(sat): register pointer to abc")
        self.red("gitlink")

    def test_green_register_pointer_commit(self):
        self.r.add_gitlink("docs/sat/decisions")
        git(self.r.root, "commit", "-q", "-m", "docs(sat): register pointer to 1234567, entry 700 [no-task]")
        rc, out = self.r.check()
        self.assertEqual(rc, 0, out)

    # TASK-3643: the OpenTherm library pointer, approved by Robert 2026-12-21. A pointer under src/libraries is a
    # firmware change, so these commits carry a bump to keep the bump check out of the gitlink cases.
    def _library_commit(self, paths, subject, bump=True):
        for p in paths:
            self.r.add_gitlink(p)
        if bump:
            (self.r.root / "src" / "OTGW-firmware" / "version.h").write_text(
                "#define _VERSION_PRERELEASE beta.2\n", encoding="utf-8")
            git(self.r.root, "add", "src/OTGW-firmware/version.h")
        git(self.r.root, "commit", "-q", "-m", subject)

    def test_green_library_pointer_commit(self):
        self._library_commit(["src/libraries/OpenTherm"], "fix(ot): library pointer to 1234567 [no-task]")
        rc, out = self.r.check()
        self.assertEqual(rc, 0, out)

    def test_red_library_pointer_without_the_words(self):
        self._library_commit(["src/libraries/OpenTherm"], "fix(ot): move the OpenTherm submodule")
        self.red("gitlink")

    def test_red_the_words_without_the_library_path(self):
        self._library_commit(["src/libraries/SimpleTelnet"], "fix(ot): library pointer to 1234567")
        self.red("gitlink")

    def test_red_library_pointer_plus_another_gitlink(self):
        # both sets of words, two pointers: the library exception needs exactly one gitlink in the commit
        self._library_commit(["src/libraries/OpenTherm", "docs/sat/decisions"],
                             "fix(ot): library pointer and register pointer")
        rc, out = self.r.check()
        self.assertEqual(rc, 1, out)
        self.assertIn("src/libraries/OpenTherm", out)

    def test_red_library_pointer_without_its_bump(self):
        self._library_commit(["src/libraries/OpenTherm"], "fix(ot): library pointer to 1234567", bump=False)
        rc, out = self.r.check()
        self.assertEqual(rc, 1, out)
        self.assertIn("bump", out)
        self.assertNotIn("gitlink", out)

    def test_red_missing_bump_and_green_with_bump(self):
        self.r.commit_file("src/OTGW-firmware/x.ino", "int a;\n", msg="firmware change without a bump")
        self.red("bump")
        r2 = Repo()
        self.addCleanup(r2.tmp.cleanup)
        (r2.root / "src" / "OTGW-firmware" / "x.ino").write_text("int a;\n", encoding="utf-8")
        (r2.root / "src" / "OTGW-firmware" / "version.h").write_text(
            "#define _VERSION_PRERELEASE beta.2\n", encoding="utf-8")
        git(r2.root, "add", "-A")
        git(r2.root, "commit", "-q", "-m", "firmware change with its bump")
        rc, out = r2.check()
        self.assertEqual(rc, 0, out)


class HookGuard(unittest.TestCase):
    """The real .githooks/pre-commit in a throw-away repo (no adr-kit there: HOME points at an empty dir)."""

    def setUp(self):
        self.r = Repo()
        self.addCleanup(self.r.tmp.cleanup)
        hooks = self.r.root / ".githooks"
        hooks.mkdir()
        shutil.copy(HOOK, hooks / "pre-commit")
        os.chmod(hooks / "pre-commit", 0o755)
        git(self.r.root, "config", "core.hooksPath", ".githooks")
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)

    def commit(self, allow=False):
        env = {**ENV, "HOME": self.home.name, "USERPROFILE": self.home.name}
        if allow:
            env["OTGW_GITLINK_ALLOW"] = "1"
        return git(self.r.root, "commit", "-m", "x", env=env, check=False)

    def test_red_staged_gitlink_is_refused(self):
        self.r.add_gitlink("docs/sat/decisions")
        res = self.commit()
        self.assertNotEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("submodule pointer", res.stderr)

    def test_green_with_the_allow_variable(self):
        self.r.add_gitlink("docs/sat/decisions")
        res = self.commit(allow=True)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_green_plain_commit(self):
        (self.r.root / "docs.md").write_text("hello\n", encoding="utf-8")
        git(self.r.root, "add", "docs.md")
        res = self.commit()
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def _merge_with_moved_pointer(self):
        """dev moves the register pointer in an allowed commit; a lane branch then merges dev (PR 733)."""
        env = {**ENV, "HOME": self.home.name, "USERPROFILE": self.home.name, "OTGW_GITLINK_ALLOW": "1"}
        git(self.r.root, "checkout", "-q", "-b", "lane")
        (self.r.root / "lane.md").write_text("lane\n", encoding="utf-8")
        git(self.r.root, "add", "lane.md")
        git(self.r.root, "commit", "-q", "-m", "lane work", env=env)
        git(self.r.root, "checkout", "-q", "dev")
        self.r.add_gitlink("docs/sat/decisions")
        git(self.r.root, "commit", "-q", "-m", "register pointer", env=env)
        git(self.r.root, "checkout", "-q", "lane")
        git(self.r.root, "merge", "--no-ff", "--no-commit", "dev", env=env)

    def test_green_merge_takes_the_pointer_of_the_merged_branch(self):
        self._merge_with_moved_pointer()
        res = self.commit()
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_red_merge_with_a_pointer_of_its_own(self):
        self._merge_with_moved_pointer()
        git(self.r.root, "update-index", "--cacheinfo", "160000,%s,%s" % ("ab" * 20, "docs/sat/decisions"))
        res = self.commit()
        self.assertNotEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("submodule pointer", res.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
