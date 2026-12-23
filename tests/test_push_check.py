"""TASK-3603: scripts/push_check.py prints one verdict line plus the numbers for a push slot.

Fixture repository in a temp dir with a fake origin/dev ref. RED against a stub that always says OK:
OTGW_PUSH_CHECK_SCRIPT=<stub> python tests/test_push_check.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = os.environ.get("OTGW_PUSH_CHECK_SCRIPT") or str(REPO_ROOT / "scripts" / "push_check.py")
STUB = "OTGW_PUSH_CHECK_SCRIPT" in os.environ
EM = "\u2014"
# Built at run time so this file holds none of the patterns the gate refuses.
ADDR = ".".join(("10", "1", "2", "3"))
ADDR2 = ".".join(("10", "9", "8", "7"))
UNIT = "otgw-" + "0123456789ab"
WINPATH = "C:/" + "Users/x"


def git(root, *a, check=True):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
                           "-c", "protocol.file.allow=always", *a],
                          cwd=root, check=check, capture_output=True, text=True, stdin=subprocess.DEVNULL)


class PushCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "repo"
        self.root.mkdir()
        git(self.root, "init", "-q", "-b", "dev")
        (self.root / "scripts").mkdir()
        for name in ("check_push_gate.py", "push_check.py"):
            src = SCRIPT if (name == "push_check.py") else str(REPO_ROOT / "scripts" / name)
            (self.root / "scripts" / name).write_text(Path(src).read_text(encoding="utf-8"), encoding="utf-8")
        (self.root / "README.md").write_text("base\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "base")
        git(self.root, "update-ref", "refs/remotes/origin/dev", "HEAD")

    def commit(self, files, msg):
        for rel, text in files.items():
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", msg)

    def run_it(self, *extra):
        return subprocess.run([sys.executable, str(self.root / "scripts" / "push_check.py"), "--no-fetch",
                               "--root", str(self.root), *extra], capture_output=True, text=True,
                              encoding="utf-8", stdin=subprocess.DEVNULL)

    def test_clean_taskfile_commit_is_ok_with_the_numbers(self):
        self.commit({"backlog/tasks/task-1 - x.md": "note\n"}, "backlog: TASK-1 note")
        r = self.run_it()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(r.stdout.startswith("push_check: OK"), r.stdout)
        self.assertIn("behind 0  ahead 1", r.stdout)
        self.assertIn("files 1  nonbacklog 0  taskfile-only yes", r.stdout)
        self.assertIn("gate counts: gitlink 0  dash 0  unitid 0  ipv4 0  path 0  codeindocs 0  (1 commits checked)", r.stdout)

    def test_a_finished_task_file_counts_as_a_task_file(self):   # TASK-3739: Backlog 2.x finishes into completed/
        self.commit({"backlog/completed/task-1 - x.md": "x\n", "backlog/archive/tasks/task-2 - y.md": "y\n"}, "backlog: TASK-1")
        self.assertIn("files 2  nonbacklog 0  taskfile-only yes", self.run_it("--taskfile-only").stdout)
        self.commit({"backlog/config.yml": "a: 1\n"}, "backlog: config")
        self.assertIn("outside backlog/tasks: backlog/config.yml", self.run_it().stdout)

    def test_dash_is_refused(self):
        self.commit({"docs/a.md": f"a {EM} b\n"}, "docs: dash")
        r = self.run_it()
        self.assertEqual(r.returncode, 1)
        self.assertIn("push_check: REFUSE (dash 1)", r.stdout)

    def test_ipv4_unitid_and_path_are_counted(self):
        self.commit({"docs/b.md": f"host {ADDR} unit {UNIT} at {WINPATH}\n"}, "docs: three findings")
        r = self.run_it()
        self.assertEqual(r.returncode, 1)
        self.assertRegex(r.stdout, r"REFUSE \(.*unitid 1.*ipv4 1.*path 1")

    def test_src_file_in_a_docs_commit_is_refused(self):
        self.commit({"src/a.ino": "x\n"}, "docs(x): carries code")
        r = self.run_it()
        self.assertEqual(r.returncode, 1)
        self.assertIn("codeindocs 1", r.stdout)

    def test_gitlink_is_refused_and_counted(self):
        sub = Path(self.tmp.name) / "sub"
        sub.mkdir()
        git(sub, "init", "-q", "-b", "main")
        (sub / "f").write_text("1")
        git(sub, "add", "-A")
        git(sub, "commit", "-q", "-m", "s")
        git(self.root, "submodule", "add", "-q", str(sub), "vendor/lib")
        git(self.root, "commit", "-q", "-m", "add gitlink")
        r = self.run_it()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("gitlink", r.stdout)
        self.assertRegex(r.stdout, r"gitlink lines in diff [1-9]")

    def test_behind_asks_for_a_rebase(self):
        self.commit({"backlog/tasks/task-2.md": "x\n"}, "backlog: TASK-2")
        git(self.root, "update-ref", "refs/remotes/origin/dev", "HEAD")
        git(self.root, "checkout", "-q", "-b", "side", "HEAD~1")
        self.commit({"backlog/tasks/task-3.md": "y\n"}, "backlog: TASK-3")
        r = self.run_it()
        self.assertEqual(r.returncode, 1)
        self.assertIn("push_check: REBASE (behind 1", r.stdout)

    def test_nothing_ahead_is_reported(self):
        r = self.run_it()
        self.assertEqual(r.returncode, 1)
        self.assertIn("push_check: NOTHING", r.stdout)

    def test_taskfile_only_flag_refuses_other_paths(self):
        self.commit({"scripts/x.py": "print(1)\n"}, "feat(tools): a tool")
        self.assertEqual(self.run_it().returncode, 0)
        r = self.run_it("--taskfile-only")
        self.assertEqual(r.returncode, 1)
        self.assertIn("outside backlog/tasks", r.stdout)
        self.assertIn("outside backlog/tasks: scripts/x.py", r.stdout)

    def test_unknown_base_is_an_error_line_not_silence(self):
        self.commit({"backlog/tasks/task-4.md": "z\n"}, "backlog: TASK-4")
        r = self.run_it("--base", "origin/nope")
        self.assertEqual(r.returncode, 1)
        self.assertIn("push_check: ERROR", r.stdout)

    def test_it_reuses_the_gate_and_carries_no_pattern_of_its_own(self):
        src = Path(SCRIPT).read_text(encoding="utf-8")
        if not STUB:
            self.assertIn("check_push_gate", src)
        for own in ("\\u2013", "C:/" + "Users", "App" + "Data", "otgw-" + "[0-9a-f]", "(?:25" + "[0-5]"):
            self.assertNotIn(own, src)

    def test_same_findings_as_the_gate_itself(self):
        self.commit({"docs/c.md": f"x {EM} y {ADDR2}\n"}, "docs: both")
        pc = self.run_it().stdout
        gt = subprocess.run([sys.executable, str(self.root / "scripts" / "check_push_gate.py"), "--root", str(self.root),
                             "--range", "origin/dev..HEAD"], capture_output=True, text=True, encoding="utf-8",
                            stdin=subprocess.DEVNULL)
        self.assertEqual(gt.returncode, 1)
        self.assertIn("dash 1", pc)
        self.assertIn("ipv4 1", pc)


if __name__ == "__main__":
    unittest.main(verbosity=2)
