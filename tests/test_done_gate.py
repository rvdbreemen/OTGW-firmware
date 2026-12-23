"""The pre-commit Done gate: a backlog task file that goes to Done with an open acceptance criterion needs a
quoted waiver line per open AC (TASK-3332, retro 2026-12-09 finding 2).

Runs the REAL .githooks/pre-commit in a scratch repo with the real scripts copied in, so a commit is
accepted or refused by the same code that runs in the repo. PRECOMMIT_HOOK=<path> runs another copy of the
hook (red check: the hook from before TASK-3332 accepts the commit, so the refusal tests fail on it).
OTGW_DONE_GATE=enforce makes the gate refuse; the default is WARN (prints, exit 0), Robert's decision of 2026-12-22 (TASK-3416).
Run: python tests/test_done_gate.py
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRECOMMIT = Path(os.environ.get("PRECOMMIT_HOOK") or ROOT / ".githooks" / "pre-commit")
TASK = "backlog/tasks/task-9001 - Example-task.md"
OTHER = "backlog/tasks/task-9002 - Other-task.md"
DM = "1580089705993605211"

BODY = """---
id: TASK-9001
title: Example task
status: {status}
labels: []
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Example.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
{acs}
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [ ] #1 Run the tests
<!-- DOD:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
{notes}
<!-- SECTION:NOTES:END -->
"""
OPEN2 = "- [ ] #1 First criterion\n- [x] #2 Second criterion\n- [ ] #3 Third criterion"
ALL_DONE = "- [x] #1 First criterion\n- [x] #2 Second criterion"


def task(status="In Progress", acs=OPEN2, notes="n"):
    return BODY.format(status=status, acs=acs, notes=notes)


def waiver(n, who=f"DM {DM}", quote="Zonder bench is goed", waived="The acceptance criterion that is waived"):
    return f'Waiver AC{n} (Robert, {who}): "{quote}" for "{waived}"'


class Repo:
    def __init__(self, d):
        self.d = d
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.invalid")
        self.git("config", "user.name", "t")
        self.git("config", "commit.gpgsign", "false")
        (Path(d) / "scripts").mkdir()
        for s in ("check_done_gate.py", "check_backlog_task_ids.py", "check_prerelease_bump.py"):
            if (ROOT / "scripts" / s).exists():
                shutil.copy(ROOT / "scripts" / s, Path(d) / "scripts" / s)
        Path(d, ".git", "info", "exclude").write_text("scripts/\n", encoding="utf-8")
        self.hooks = Path(d, ".git", "hooks-under-test")   # only pre-commit: the commit-msg hook is not under test
        self.hooks.mkdir()
        shutil.copy(PRECOMMIT, self.hooks / "pre-commit")
        self.write("README.md", "x\n")
        self.commit("base")

    def git(self, *args, env=None, check=True):
        r = subprocess.run(["git", *args], cwd=self.d, capture_output=True, text=True, env=env)
        if check and r.returncode != 0:
            raise RuntimeError(r.stderr)
        return r

    def write(self, path, text):
        p = Path(self.d, path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")
        self.git("add", path)

    def commit(self, msg, enforce=False):
        env = dict(os.environ)
        env.pop("OTGW_DONE_GATE", None)
        if enforce:
            env["OTGW_DONE_GATE"] = "enforce"
        return self.git("-c", f"core.hooksPath={self.hooks}", "commit", "-q", "-m", msg,
                        env=env, check=False)


class DoneGate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Repo(self.tmp.name)
        self.repo.write(TASK, task("In Progress"))
        self.assertEqual(self.repo.commit("add task").returncode, 0)

    def tearDown(self):
        self.tmp.cleanup()

    def go_done(self, notes="n", acs=OPEN2, enforce=True):
        self.repo.write(TASK, task("Done", acs=acs, notes=notes))
        return self.repo.commit("done", enforce=enforce)

    def test_done_with_open_acs_is_refused_and_lists_them(self):
        r = self.go_done()
        self.assertNotEqual(r.returncode, 0, r.stderr)
        self.assertIn("AC1", r.stderr)
        self.assertIn("AC3", r.stderr)
        self.assertNotIn("AC2", r.stderr)          # AC2 is ticked
        self.assertNotIn("Run the tests", r.stderr)  # a Definition of Done item is not an AC

    def test_warn_mode_prints_the_same_list_and_lets_the_commit_through(self):
        r = self.go_done(enforce=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("AC1", r.stderr)
        self.assertIn("AC3", r.stderr)

    def test_a_waiver_line_per_open_ac_lets_it_through(self):
        r = self.go_done(notes=waiver(1) + "\n" + waiver(3, "interactive 07:21"))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_one_waiver_missing_is_refused_and_names_that_ac(self):
        r = self.go_done(notes=waiver(1))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("AC3", r.stderr)
        self.assertNotIn("AC1 ", r.stderr.replace("AC1)", "AC1 "))

    def test_a_malformed_waiver_does_not_count(self):
        for bad in ('Waiver AC1 (Robert, DM 123): "q q q" for "The acceptance criterion that is waived"',   # id too short
                    f'Waiver AC1 (Robert, DM {DM}): "Zonder bench is goed"',   # the old form, no for-text (TASK-3401)
                    f'Waiver AC1b (Robert, DM {DM}): "A" for "The acceptance criterion that is waived"',   # letter suffix
                    f'Waiver AC1 (Robert, DM {DM}): "" for "The acceptance criterion that is waived"',   # no quote
                    f'Waiver (Robert, DM {DM}): "no ac number" for "The acceptance criterion that is waived"',      # no AC number
                    f'Waiver AC1 (Sergeant D, DM {DM}): "wrong who" for "The acceptance criterion that is waived"',
                    f'Waiver AC1 (Robert, interactive 7:5): "bad time" for "The acceptance criterion that is waived"'):
            r = self.go_done(notes=bad + "\n" + waiver(3))
            self.assertNotEqual(r.returncode, 0, bad)
            self.repo.git("reset", "-q", "--hard", "HEAD")

    def test_all_acs_ticked_passes_even_without_a_final_summary(self):
        # Known gap, out of scope (TASK-3332 notes): the gate does not require a Final Summary.
        r = self.go_done(acs=ALL_DONE)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_task_that_was_already_done_is_not_blocked_by_a_notes_edit(self):
        self.assertEqual(self.go_done(notes=waiver(1) + "\n" + waiver(3)).returncode, 0)
        self.repo.write(TASK, task("Done", notes="later note, no waiver lines"))
        r = self.repo.commit("notes only", enforce=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_renaming_a_task_that_was_already_done_is_not_a_transition(self):
        # The backlog CLI renames the file when the title changes. The new path has no HEAD version, but the task
        # was Done before; found by running the gate over the history of origin/dev (29b123e74 renamed 7 Done tasks).
        # Done long ago with open ACs and no waiver lines (the gate did not exist yet): WARN mode lets it in.
        self.assertEqual(self.go_done(enforce=False).returncode, 0)
        renamed = "backlog/tasks/task-9001 - Renamed-task.md"
        self.repo.git("mv", TASK, renamed)
        self.repo.write(renamed, task("Done", notes="renamed"))
        r = self.repo.commit("rename", enforce=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_task_that_is_not_going_to_done_is_not_checked(self):
        self.repo.write(TASK, task("In Review", notes="x"))
        r = self.repo.commit("review", enforce=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_new_task_file_that_is_created_done_is_checked(self):
        self.repo.write(OTHER, task("Done").replace("TASK-9001", "TASK-9002"))
        r = self.repo.commit("new done", enforce=True)
        self.assertNotEqual(r.returncode, 0)

    # TASK-3739: Backlog 2.x moves a finished task to backlog/completed; 1.x archived it to backlog/archive/tasks.
    def move(self, folder, text):
        (Path(self.tmp.name) / TASK).unlink()
        self.repo.git("add", "-A", "backlog")
        self.repo.write(TASK.replace("backlog/tasks", folder), text)

    def test_done_and_moved_away_in_one_commit_is_refused(self):
        for folder in ("backlog/completed", "backlog/archive/tasks"):
            with self.subTest(folder=folder):
                self.move(folder, task("Done"))
                r = self.repo.commit("done and moved", enforce=True)
                self.assertNotEqual(r.returncode, 0, r.stderr)
                self.assertIn("AC1", r.stderr)
                self.repo.git("reset", "-q", "--hard")

    def test_moving_an_unchanged_done_task_is_not_a_transition(self):
        self.assertEqual(self.go_done(enforce=False).returncode, 0)
        self.move("backlog/completed", task("Done", acs=OPEN2, notes="n"))
        r = self.repo.commit("migration", enforce=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("[done-gate]", r.stderr)

    def test_a_file_name_with_an_accent_is_checked(self):
        self.repo.write("backlog/tasks/task-9003 - Één-taak.md", task("Done").replace("9001", "9003"))
        self.assertNotEqual(self.repo.commit("accent", enforce=True).returncode, 0)

    def test_a_commit_without_task_files_runs_no_check(self):
        self.repo.write("README.md", "y\n")
        r = self.repo.commit("readme", enforce=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_parent_of_5881e7974_with_done_and_open_acs_is_refused(self):
        # The real TASK-3282 file one commit before the coordinator ticked AC6 and AC7: Done with both open.
        g = subprocess.run(["git", "-C", str(ROOT), "ls-tree", "--name-only", "5881e7974^", "backlog/tasks/"],
                           capture_output=True, text=True)
        names = [n for n in g.stdout.splitlines() if "task-3282 " in n]
        if not names:
            self.skipTest("commit 5881e7974 is not in this clone")
        old = subprocess.run(["git", "-C", str(ROOT), "show", f"5881e7974^:{names[0]}"],
                             capture_output=True, text=True, encoding="utf-8").stdout
        self.assertIn("status: In Progress", old)
        self.repo.write(names[0], old)
        self.assertEqual(self.repo.commit("3282 parent").returncode, 0)
        self.repo.write(names[0], old.replace("status: In Progress", "status: Done", 1))
        r = self.repo.commit("3282 done with open ACs", enforce=True)
        self.assertNotEqual(r.returncode, 0, "the gate let TASK-3282 go Done with AC6 and AC7 open")
        self.assertIn("AC6", r.stderr)
        self.assertIn("AC7", r.stderr)


if __name__ == "__main__":
    unittest.main()
