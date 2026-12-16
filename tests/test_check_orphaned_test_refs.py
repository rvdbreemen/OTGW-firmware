"""TASK-3331: scripts/check_orphaned_test_refs.py runs for real, on temporary git repositories and on the
real history of this repository. Nothing here re-implements the check: every case calls the script as the
pre-push hook does.

Red/green: the same range is refused/named while a test still uses the removed identifier and is quiet when
the range also fixes the test.
"""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "check_orphaned_test_refs.py")
ZERO = "0" * 40


def run_script(repo, *args, stdin=None):
    p = subprocess.run([sys.executable, SCRIPT, "--root", repo, *args], input=stdin,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stderr


def git(repo, *args):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


class TempRepo(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.repo = self._td.name
        git(self.repo, "init", "-q", "-b", "dev")
        git(self.repo, "config", "user.email", "t@example.invalid")
        git(self.repo, "config", "user.name", "t")
        git(self.repo, "config", "commit.gpgsign", "false")
        self.write("src/OTGW-firmware/core.ino", "int legacyCounterName = 1;\nint keepThisOne = 2;\n")
        self.write("tests/test_core.py", "assert 'legacyCounterName' in SOURCE\n")
        self.base = self.commit("base")

    def tearDown(self):
        self._td.cleanup()

    def write(self, rel, text):
        p = os.path.join(self.repo, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)

    def commit(self, msg):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", msg)
        return git(self.repo, "rev-parse", "HEAD")

    def check(self, *args):
        return run_script(self.repo, "--range", f"{self.base}..HEAD", "--allow",
                          os.path.join(self.repo, "allow.txt"), *args)


class TestRedGreen(TempRepo):
    def test_red_removed_identifier_still_used_by_a_test(self):
        self.write("src/OTGW-firmware/core.ino", "int keepThisOne = 2;\n")
        self.commit("remove the counter")
        rc, err = self.check("--mode", "refuse")
        self.assertEqual(rc, 1, err)
        self.assertIn("tests/test_core.py", err)
        self.assertIn("legacyCounterName", err)

    def test_green_same_range_fixes_the_test(self):
        self.write("src/OTGW-firmware/core.ino", "int keepThisOne = 2;\n")
        self.commit("remove the counter")
        self.write("tests/test_core.py", "assert 'keepThisOne' in SOURCE\n")
        self.commit("follow the removal in the test")
        rc, err = self.check("--mode", "refuse")
        self.assertEqual((rc, err), (0, ""))

    def test_green_test_touched_in_the_same_commit(self):
        self.write("src/OTGW-firmware/core.ino", "int keepThisOne = 2;\n")
        self.write("tests/test_core.py", "# the old name legacyCounterName is gone\n")
        self.commit("remove the counter and say so in the test")
        rc, err = self.check("--mode", "refuse")
        self.assertEqual((rc, err), (0, ""))

    def test_rename_is_flagged(self):
        self.write("src/OTGW-firmware/core.ino", "int renamedCounter = 1;\nint keepThisOne = 2;\n")
        self.commit("rename the counter")
        rc, err = self.check("--mode", "refuse")
        self.assertEqual(rc, 1, err)
        self.assertIn("legacyCounterName", err)

    def test_moved_inside_src_is_not_flagged(self):
        self.write("src/OTGW-firmware/core.ino", "int keepThisOne = 2;\n")
        self.write("src/OTGW-firmware/other.ino", "int legacyCounterName = 1;\n")
        self.commit("move the counter to another file")
        rc, err = self.check("--mode", "refuse")
        self.assertEqual((rc, err), (0, ""))

    def test_still_used_elsewhere_in_src_is_not_flagged(self):
        self.write("src/OTGW-firmware/other.ino", "int legacyCounterName = 3;" + chr(10))
        self.base = self.commit("second user of the identifier")
        self.write("src/OTGW-firmware/core.ino", "int keepThisOne = 2;" + chr(10))
        self.commit("remove one of the two uses")
        rc, err = self.check("--mode", "refuse")
        self.assertEqual((rc, err), (0, ""))

    def test_short_token_is_ignored(self):
        self.write("src/OTGW-firmware/core.ino", "int ab12 = 1;\nint keepThisOne = 2;\n")
        self.write("tests/test_core.py", "x = 'ab12'\n")
        self.base = self.commit("short token baseline")
        self.write("src/OTGW-firmware/core.ino", "int keepThisOne = 2;\n")
        self.commit("remove the short token")
        rc, err = self.check("--mode", "refuse")
        self.assertEqual((rc, err), (0, ""))

    def test_allow_list_suppresses_the_token(self):
        self.write("src/OTGW-firmware/core.ino", "int keepThisOne = 2;\n")
        self.commit("remove the counter")
        self.write("allow.txt", "# a test asserts the old name is gone\nlegacyCounterName  # reason\n")
        rc, err = self.check("--mode", "refuse")
        self.assertEqual((rc, err), (0, ""))

    def test_commit_without_src_change_is_ignored(self):
        self.write("docs/readme.md", "legacyCounterName is mentioned here\n")
        self.commit("docs only")
        rc, err = self.check("--mode", "refuse")
        self.assertEqual((rc, err), (0, ""))


class TestFilter(TempRepo):
    """Identifier-like tokens are reported, plain lowercase words are not (known blind spot)."""

    def remove_all(self, names):
        self.write("src/OTGW-firmware/core.ino", "".join(f"int {n} = 1;" + chr(10) for n in names))
        self.write("tests/test_names.py", "".join(f"use('{n}')" + chr(10) for n in names))
        self.base = self.commit("baseline with names")
        self.write("src/OTGW-firmware/core.ino", "int keepThisOne = 2;" + chr(10))
        self.commit("remove the names")

    def test_identifier_like_tokens_are_reported(self):
        self.remove_all(["SAT_L3", "sendApiBusyLowHeap", "satSetL2"])
        rc, err = self.check("--mode", "refuse")
        self.assertEqual(rc, 1, err)
        for n in ("SAT_L3", "sendApiBusyLowHeap", "satSetL2"):
            self.assertIn(n, err)

    def test_plain_lowercase_words_are_not_reported(self):
        self.remove_all(["widest", "divided"])
        rc, err = self.check("--mode", "refuse")
        self.assertEqual((rc, err), (0, ""))

    def test_blind_spot_single_lowercase_word_name_is_not_seen(self):
        self.remove_all(["process"])
        rc, err = self.check("--mode", "refuse")
        self.assertEqual((rc, err), (0, ""))


class TestMode(TempRepo):
    def setUp(self):
        super().setUp()
        self.write("src/OTGW-firmware/core.ino", "int keepThisOne = 2;\n")
        self.commit("remove the counter")

    def test_warn_mode_reports_but_exits_zero(self):
        rc, err = self.check("--mode", "warn")
        self.assertEqual(rc, 0)
        self.assertIn("legacyCounterName", err)
        self.assertIn("warning", err)

    def test_auto_mode_follows_the_refuse_date(self):
        # The refuse date moves (coordinator decision), so the test reads it from the script instead of hard-coding it.
        import datetime, re
        with open(SCRIPT, encoding="utf-8") as fh:
            refuse_from = re.search(r'^REFUSE_FROM = "(\d{4}-\d{2}-\d{2})"', fh.read(), re.M).group(1)
        day_before = (datetime.date.fromisoformat(refuse_from) - datetime.timedelta(days=1)).isoformat()
        rc, err = self.check("--today", day_before)
        self.assertEqual(rc, 0, err)
        self.assertIn("legacyCounterName", err)
        rc, err = self.check("--today", refuse_from)
        self.assertEqual(rc, 1, err)
        self.assertIn("push refused", err)


class TestPrePush(TempRepo):
    def push_line(self, remote_sha):
        tip = git(self.repo, "rev-parse", "HEAD")
        return f"refs/heads/lane {tip} refs/heads/dev {remote_sha}\n"

    def test_pre_push_reads_the_ref_lines_from_stdin(self):
        self.write("src/OTGW-firmware/core.ino", "int keepThisOne = 2;\n")
        self.commit("remove the counter")
        rc, err = run_script(self.repo, "--pre-push", "--ref", self.base, "--mode", "refuse",
                             "--allow", os.path.join(self.repo, "allow.txt"),
                             stdin=self.push_line(self.base))
        self.assertEqual(rc, 1, err)
        self.assertIn("tests/test_core.py", err)

    def test_pre_push_skips_deletes_tags_main_and_release(self):
        self.write("src/OTGW-firmware/core.ino", "int keepThisOne = 2;\n")
        tip = self.commit("remove the counter")
        lines = (f"(delete) {ZERO} refs/heads/dev {tip}\n"
                 f"refs/tags/v1 {tip} refs/tags/v1 {ZERO}\n"
                 f"refs/heads/main {tip} refs/heads/main {self.base}\n"
                 f"refs/heads/r {tip} refs/heads/release/2.x {self.base}\n")
        rc, err = run_script(self.repo, "--pre-push", "--ref", self.base, "--mode", "refuse",
                             "--allow", os.path.join(self.repo, "allow.txt"), stdin=lines)
        self.assertEqual((rc, err), (0, ""))


class TestHookWiring(TempRepo):
    """.githooks/pre-push really calls the script (warn-only: the push goes through)."""

    def setUp(self):
        super().setUp()
        import shutil
        os.makedirs(os.path.join(self.repo, ".githooks"))
        os.makedirs(os.path.join(self.repo, "scripts"))
        shutil.copy(os.path.join(ROOT, ".githooks", "pre-push"), os.path.join(self.repo, ".githooks", "pre-push"))
        shutil.copy(SCRIPT, os.path.join(self.repo, "scripts", "check_orphaned_test_refs.py"))
        git(self.repo, "update-ref", "refs/remotes/origin/dev", self.base)
        self.write("src/OTGW-firmware/core.ino", "int keepThisOne = 2;" + chr(10))
        self.tip = self.commit("remove the counter")

    def hook(self, env_extra=None):
        env = dict(os.environ, **(env_extra or {}))
        line = f"refs/heads/lane {self.tip} refs/heads/lane {ZERO}" + chr(10)
        p = subprocess.run(["sh", ".githooks/pre-push"], cwd=self.repo, input=line, env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        return p.returncode, p.stderr

    def test_hook_warns_and_lets_the_push_through(self):
        rc, err = self.hook()
        self.assertIn("[orphan-ref]", err)
        self.assertIn("tests/test_core.py", err)
        self.assertIn("legacyCounterName", err)
        self.assertEqual(rc, 0, err)

    def test_hook_bypass_variable(self):
        rc, err = self.hook({"OTGW_ORPHANREF_HOOK_DISABLE": "1"})
        self.assertNotIn("legacyCounterName", err)
        self.assertIn("disabled", err)


class TestRealHistory(unittest.TestCase):
    """The two commits the retro names. A clone that lacks them (shallow) must fail loudly, never pass."""

    CAUSE = "90b748952"   # TASK-3284 removed SAT_L3 and left three tests red for two days
    REPAIR = "285eacd62"  # TASK-3326 repaired the last three tests

    def need(self, sha):
        r = subprocess.run(["git", "-C", ROOT, "cat-file", "-e", sha + "^{commit}"], capture_output=True)
        if r.returncode != 0:
            self.fail(f"commit {sha} is not in this clone (shallow clone?): run `git fetch --unshallow` "
                      f"(or fetch origin/dev in full) before running this test; it does not skip")

    def test_red_on_the_cause_commit_names_the_three_files(self):
        self.need(self.CAUSE)
        rc, err = run_script(ROOT, "--range", f"{self.CAUSE}^..{self.CAUSE}", "--mode", "refuse")
        self.assertEqual(rc, 1, err)
        for f in ("tests/test_sat_consumption.py",
                  "tests/webui/sat-hot-water-one-card.test.mjs",
                  "tests/webui/sat-target-not-in-settings.test.mjs"):
            self.assertIn(f, err)
        self.assertIn("SAT_L3", err)

    def test_green_on_the_repair_commit(self):
        self.need(self.REPAIR)
        rc, err = run_script(ROOT, "--range", f"{self.REPAIR}^..{self.REPAIR}", "--mode", "refuse")
        self.assertEqual((rc, err), (0, ""))


if __name__ == "__main__":
    unittest.main()
