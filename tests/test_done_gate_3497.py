"""TASK-3497: the Done gate quotes a waiver line of the wrong form and knows the narrow `Superseded AC<N>` form.

Runs the REAL .githooks/pre-commit in a scratch repo, like tests/test_done_gate.py. GATE_SCRIPT=<path> runs another
copy of scripts/check_done_gate.py (red check: the script from before TASK-3497 does not quote the line and does not
know Superseded). Robert approved the narrow form as "A ja" (DM 1583012354218532888, relayed by the coordinator).

Run: python tests/test_done_gate_3497.py
"""
import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GATE = Path(os.environ.get("GATE_SCRIPT") or ROOT / "scripts" / "check_done_gate.py")
_spec = importlib.util.spec_from_file_location("test_done_gate_base", ROOT / "tests" / "test_done_gate.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

TASK = base.TASK
REPL = "backlog/tasks/task-9100 - Replacement-task.md"
ONE_OPEN = "- [ ] #1 First criterion that is met elsewhere"
TWO_OPEN = ONE_OPEN + "\n- [ ] #2 Second criterion without evidence"
SUP = "Superseded AC1: TASK-9100 | the same check runs in the replacement task"
OLD_FORM = 'Waiver AC1 (Robert, interactive 09:41): "Epic naar done."'


def task_with_summary(status, acs, notes, summary):
    t = base.task(status, acs=acs, notes=notes)
    return t.replace("## Implementation Notes", "## Final Summary\n\n<!-- SECTION:FINAL_SUMMARY:BEGIN -->\n"
                     + summary + "\n<!-- SECTION:FINAL_SUMMARY:END -->\n\n## Implementation Notes")


class Gate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = base.Repo(self.tmp.name)
        shutil.copy(GATE, Path(self.tmp.name) / "scripts" / "check_done_gate.py")
        self.repo.write(TASK, base.task("In Progress", acs=ONE_OPEN))
        self.assertEqual(self.repo.commit("add task").returncode, 0)

    def tearDown(self):
        self.tmp.cleanup()

    def replacement(self, status):
        self.repo.write(REPL, base.task(status, acs=base.ALL_DONE).replace("9001", "9100"))
        self.assertEqual(self.repo.commit("replacement", enforce=False).returncode, 0)

    def done(self, notes, acs=ONE_OPEN, summary=None, enforce=True):
        text = (task_with_summary("Done", acs, notes, summary) if summary is not None
                else base.task("Done", acs=acs, notes=notes))
        self.repo.write(TASK, text)
        return self.repo.commit("done", enforce=enforce)

    # step 1: the line of the wrong form is quoted
    def test_an_old_form_waiver_line_is_quoted_in_the_refusal(self):
        r = self.done(OLD_FORM)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(OLD_FORM, r.stderr)

    def test_a_form_correct_line_prints_no_rejected_line(self):
        r = self.done(base.waiver(1))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("line not accepted", r.stderr)

    # step 2: Superseded
    def test_superseded_by_a_done_task_passes_and_is_printed(self):
        self.replacement("Done")
        r = self.done(SUP, summary="Met in TASK-9100.")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("SUPERSEDED AC1 by TASK-9100", r.stderr + r.stdout)

    def test_superseded_by_a_finished_task_in_completed_passes(self):
        self.repo.write(REPL.replace("backlog/tasks", "backlog/completed"),
                        base.task("Done", acs=base.ALL_DONE).replace("9001", "9100"))
        self.assertEqual(self.repo.commit("replacement", enforce=False).returncode, 0)
        r = self.done(SUP, summary="Met in TASK-9100.")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_superseded_by_a_task_in_review_passes(self):
        self.replacement("In Review")
        self.assertEqual(self.done(SUP, summary="Met in TASK-9100.").returncode, 0)

    def test_superseded_by_a_task_that_is_not_done_is_refused(self):
        self.replacement("In Progress")
        r = self.done(SUP)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not Done or In Review", r.stderr)

    def test_superseded_by_a_task_that_does_not_exist_is_refused(self):
        r = self.done(SUP)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("has no task file", r.stderr)

    def test_a_bare_superseded_line_is_refused(self):
        r = self.done("Superseded AC1: done elsewhere")
        self.assertNotEqual(r.returncode, 0)

    def test_superseded_by_a_commit_that_is_an_ancestor_passes(self):
        head = self.repo.git("rev-parse", "HEAD").stdout.strip()[:10]
        r = self.done(f"Superseded AC1: {head} | landed in that commit of the base", summary=f"Met in {head}.")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_superseded_by_a_commit_that_is_no_ancestor_is_refused(self):
        r = self.done("Superseded AC1: deadbeef1 | there is no such commit in this repository")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not an ancestor", r.stderr)

    def test_one_superseded_ac_does_not_cover_another_open_ac(self):
        self.replacement("Done")
        self.repo.write(TASK, base.task("In Progress", acs=TWO_OPEN))
        self.assertEqual(self.repo.commit("two acs").returncode, 0)
        r = self.done(SUP, acs=TWO_OPEN)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("AC2", r.stderr)

    def test_all_acs_superseded_needs_the_final_summary_to_name_the_replacement(self):
        self.replacement("Done")
        self.assertNotEqual(self.done(SUP, summary="Closed.").returncode, 0)
        self.assertEqual(self.done(SUP, summary="Met in TASK-9100.").returncode, 0)

    def test_warn_mode_still_prints_the_superseded_use(self):
        self.replacement("Done")
        r = self.done(SUP, summary="Met in TASK-9100.", enforce=False)
        self.assertEqual(r.returncode, 0)
        self.assertIn("SUPERSEDED AC1 by TASK-9100", r.stderr + r.stdout)


if __name__ == "__main__":
    unittest.main()
