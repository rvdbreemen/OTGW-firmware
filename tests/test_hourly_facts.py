"""TASK-3610: scripts/hourly_facts.py prints the facts of the hourly update and is never silent.

Fixture repository and fixture ledgers in a temp dir. RED against a stub that prints nothing:
OTGW_HOURLY_FACTS_SCRIPT=<stub> python tests/test_hourly_facts.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = os.environ.get("OTGW_HOURLY_FACTS_SCRIPT") or str(REPO_ROOT / "scripts" / "hourly_facts.py")
LEDGER = """# Build X
## Log
| time | who | type | fact | evidence |
| 2026-12-20 09:44 | dev | build | BUILD ok | build/ |
| 2026-12-20 10:10 | bench-tester | bench | OTA ok | e |
| 2026-12-20 10:50 | bench-tester | soak | 60 min | e |
| 2026-12-19 23:50 | dev | build | yesterday | e |
"""


def git(root, *a):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a],
                   cwd=root, check=True, capture_output=True, stdin=subprocess.DEVNULL)


class Facts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.root = base / "repo"
        self.root.mkdir()
        git(self.root, "init", "-q", "-b", "dev")
        (self.root / "src/OTGW-firmware").mkdir(parents=True)
        (self.root / "src/OTGW-firmware/version.h").write_text('#define _VERSION_PRERELEASE beta.700\n')
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "base")
        git(self.root, "tag", "v2.0.0-beta.641")
        git(self.root, "tag", "v2.0.0-beta.642")
        git(self.root, "tag", "v2.0.0-beta.99")
        self.base_sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=self.root, capture_output=True,
                                       text=True).stdout.strip()
        (self.root / "backlog/tasks").mkdir(parents=True)
        (self.root / "backlog/tasks/task-1.md").write_text("x")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "backlog: TASK-3001 and TASK-3002.1 note")
        (self.root / "src/a.ino").write_text("y")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "fix: no task id here")
        git(self.root, "update-ref", "refs/remotes/origin/dev", "HEAD")
        self.builds = base / "OTGW-field-data" / "_builds"
        self.builds.mkdir(parents=True)
        (self.builds / "2.0.0-beta.700+abc.md").write_text(LEDGER)

    def run_it(self, *extra, stamp="2026-12-20 12:26"):
        return subprocess.run([sys.executable, SCRIPT, "--stamp", stamp, "--root", str(self.root), *extra],
                              capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL)

    def test_commits_with_task_ids_and_areas(self):
        r = self.run_it("--since", self.base_sha)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("commits since %s: 2" % self.base_sha, r.stdout)
        self.assertRegex(r.stdout, r"\[backlog\] TASK-3001,TASK-3002\.1 backlog:")
        self.assertRegex(r.stdout, r"\[src\] - fix: no task id here")

    def test_zero_commits_still_prints_a_line(self):
        r = self.run_it("--since", "origin/dev")
        self.assertIn("commits since origin/dev: 0", r.stdout)

    def test_no_since_prints_a_line(self):
        r = self.run_it()
        self.assertIn("commits: no --since given", r.stdout)

    def test_prerelease_and_the_highest_tag_by_number(self):
        r = self.run_it("--since", self.base_sha)
        self.assertIn("prerelease on origin/dev: beta.700", r.stdout)
        self.assertIn("last published beta tag: v2.0.0-beta.642", r.stdout)

    def test_ledger_rows_of_the_stamp_day_only(self):
        r = self.run_it("--since", self.base_sha, "--builds", str(self.builds))
        self.assertIn("ledger rows dated 2026-12-20: 3 (bench 1, build 1, soak 1)", r.stdout)
        self.assertIn("2.0.0-beta.700+abc", r.stdout)

    def test_ledger_directory_missing_prints_a_line(self):
        r = self.run_it("--builds", str(Path(self.tmp.name) / "nope"))
        self.assertIn("ledgers: directory not found", r.stdout)

    def test_limits_not_given_and_not_found_print_a_line(self):
        self.assertIn("slots: no --limits given", self.run_it().stdout)
        self.assertIn("slots: limits tool not found", self.run_it("--limits", str(Path(self.tmp.name) / "x.py")).stdout)

    def test_limits_output_is_passed_through(self):
        fake = Path(self.tmp.name) / "limits.py"
        fake.write_text("print('cpu=10%')\nprint('heavy allowed: True')\n")
        self.assertIn("slots: cpu=10% / heavy allowed: True", self.run_it("--limits", str(fake)).stdout)

    def test_bad_stamp_exits_2(self):
        r = self.run_it(stamp="12:26")
        self.assertEqual(r.returncode, 2)

    def test_the_stamp_is_echoed_and_the_script_never_reads_the_clock(self):
        r = self.run_it()
        self.assertIn("stamp: 2026-12-20 12:26 (given)", r.stdout)
        src = Path(SCRIPT).read_text(encoding="utf-8")
        for bad in ("import time", "import datetime", "from datetime", "time.time(", "now()"):
            self.assertNotIn(bad, src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
