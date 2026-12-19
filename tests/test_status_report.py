"""scripts/status_report.py on fixtures: tasks per status, open bench/field ACs, per-build columns, builds without a ledger,
ledger rows without a TASK id (otgw-docs, 2026-12-19). Read-only: the test also checks that it writes only the output file.
RED run: OTGW_STATUS_REPORT_MODULE=<a stub whose main() writes an empty board> python -m pytest -q tests/test_status_report.py
Run: python -m pytest -q tests/test_status_report.py
"""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MODULE = Path(os.environ.get("OTGW_STATUS_REPORT_MODULE", REPO / "scripts" / "status_report.py"))
spec = importlib.util.spec_from_file_location("status_report_under_test", MODULE)
SR = importlib.util.module_from_spec(spec)
spec.loader.exec_module(SR)

TASK = """---
id: TASK-{id}
title: {title}
status: {status}
assignee:
  - '@claude'
labels:
  - sat
milestone: {milestone}
---

## Acceptance Criteria
<!-- AC:BEGIN -->
{acs}
<!-- AC:END -->
"""

LEDGER = """# Build {name}: the one truth for this build (ledger)

## STATUS (coordinator rewrites this block)

- Stage: {stage}.
- Source:

## Log (append-only)

| time | who | type | fact | evidence |
|---|---|---|---|---|
{rows}
"""


class StatusReport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.tasks, self.builds = t / "tasks", t / "builds"
        self.tasks.mkdir()
        self.builds.mkdir()
        self.out = t / "out" / "status_board.md"
        (self.tasks / "task-101 - a.md").write_text(TASK.format(id=101, title="Landed fix", status="In Review", milestone="2.0.0",
            acs="- [x] #1 host test green\n- [ ] #2 Bench on .76 by the bench-tester"), encoding="utf-8")
        (self.tasks / "task-102 - b.md").write_text(TASK.format(id=102, title="Open work", status="In Progress", milestone="",
            acs="- [ ] #1 write the code\n- [ ] #2 soak of 60 min on a unit"), encoding="utf-8")
        (self.tasks / "task-103 - c.md").write_text(TASK.format(id=103, title="Old", status="Done", milestone="2.0.0",
            acs="- [x] #1 done"), encoding="utf-8")
        (self.builds / "2.0.0-beta.700+aaaaaaa.md").write_text(LEDGER.format(name="700", stage="not published", rows=(
            "| 2026-12-19 10:00 | otgw-dev | build | BUILD TASK-101 sha256 abc | build/ |\n"
            "| 2026-12-19 10:30 | bench-tester | bench | TASK-101 OTA ok boot clean | EVIDENCE.md |\n"
            "| 2026-12-19 11:30 | bench-tester | soak | TASK-101 SOAK DONE 60 min | EVIDENCE.md |\n"
            "| 2026-12-19 12:00 | docs | publish | PUBLISHED v2.0.0-beta.700 TASK-101 | url |")), encoding="utf-8")
        (self.builds / "2.0.0-beta.701+bbbbbbb.md").write_text(LEDGER.format(name="701", stage="not published", rows=(
            "| 2026-12-19 13:00 | otgw-dev | build | BUILD for TASK-102 sha256 def | build/ |\n"
            "| 2026-12-19 13:05 | otgw-dev | test | run_tests green | out.txt |")), encoding="utf-8")
        (self.builds / "beta629_discord_parts.md").write_text("not a ledger", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_report(self, extra=()):
        before = sorted(p.name for p in Path(self.tmp.name).rglob("*"))
        rc = SR.main(["--tasks-dir", str(self.tasks), "--builds-dir", str(self.builds), "--out", str(self.out),
                      "--no-git", "--now", "2026-12-19 14:00", *extra])
        self.assertEqual(rc, 0)
        after = sorted(p.name for p in Path(self.tmp.name).rglob("*"))
        self.assertEqual(sorted(set(after) - set(before)), ["out", "status_board.md"])   # nothing else written
        return self.out.read_text(encoding="utf-8")

    def test_tasks_per_status_and_bench_acs(self):
        text = self.run_report()
        self.assertIn("| In Review | 1 |", text)
        self.assertIn("| In Progress | 1 |", text)
        self.assertIn("| Done | 1 |", text)
        self.assertIn("Open tasks without a milestone: 1.", text)
        self.assertRegex(text, r"\| 101 \| 1/2 \| #2 \|")      # one open AC, the bench one
        self.assertRegex(text, r"\| 102 \| 2/2 \| #2 \|")      # the soak AC counts, the code AC does not

    def test_build_columns(self):
        text = self.run_report()
        self.assertRegex(text, r"\| 2\.0\.0-beta\.700\+aaaaaaa \| 101 \| yes \| done \| yes \| no \| 0 \|")
        self.assertRegex(text, r"\| 2\.0\.0-beta\.701\+bbbbbbb \| 102 \| no \| no \| no \| YES \| 1 \|")
        self.assertIn("## Builds waiting for bench\n\n2.0.0-beta.701+bbbbbbb", text)
        self.assertNotIn("discord_parts", text)

    def test_header_names_date_and_source(self):
        text = self.run_report()
        self.assertIn("Date 2026-12-19, generated 14:00", text)
        self.assertIn("from origin/dev n/a (--no-git)", text)
        self.assertEqual(len(SR.git_head(self.tmp.name)) > 0, True)   # not a git repo: 'unknown', never a crash

    def test_rows_without_task_id_listed(self):
        text = self.run_report()
        self.assertIn("## Ledger rows without a TASK id (1)", text)
        self.assertIn("run_tests green", text)

    def test_builds_without_ledger_from_version_bumps(self):
        log = "+#define _VERSION_PRERELEASE beta.699\n+#define _VERSION_PRERELEASE beta.700\n+#define _VERSION_PRERELEASE beta.701\n+#define _VERSION_PRERELEASE beta.702\n"
        self.assertEqual(SR.bumps_from_log(log), [699, 700, 701, 702])
        ledgers = [SR.read_ledger(p) for p in sorted(self.builds.glob("2.0.0-*.md"))]
        text = SR.render(SR.read_tasks(self.tasks), ledgers, SR.bumps_from_log(log), 699, SR.datetime.datetime(2026, 12, 19, 14, 0))
        self.assertIn("beta.699, beta.702", text)


if __name__ == "__main__":
    unittest.main()
