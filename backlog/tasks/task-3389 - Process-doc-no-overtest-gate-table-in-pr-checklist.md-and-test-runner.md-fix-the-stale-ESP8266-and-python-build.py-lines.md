---
id: TASK-3389
title: >-
  Process doc: no-overtest gate table in pr-checklist.md and test-runner.md, fix
  the stale ESP8266 and python build.py lines
status: Done
assignee:
  - '@claude-docs'
created_date: '2026-12-10T22:05:40Z'
updated_date: '2026-12-31T14:00:00Z'
labels:
  - docs
  - process
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1321000
field_updated_at:
  content: '2026-12-31T13:49:51.328Z'
workflow_history:
  - at: '2026-12-31T13:49:51Z'
    checked: {ac: [1, 2, 3, 4]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Docs only. From the 2026-12-10 optimisation audit (plan items A1 and A5, source: the coordinator's audit plan opt_plan.md sections 2 and 3). Today a task pays one to three full test sweeps that add no evidence (one sweep alone took 64 min under load, an estimate from the audit), and docs/guides/pr-checklist.md still tells agents to build ESP8266 and run python build.py, which the hard rules forbid. This task writes down which change type must run what and what must not be rerun, in one authoritative place, and fixes the stale lines. No gate, hook or script changes. Evidence rules that never relax stay: bug fixes keep red on old code and green on the fix, every pushed githash gets a build and a ledger line, the bench-tester flashes and checks the githash.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 docs/guides/pr-checklist.md carries the change-type table with a must-run and a must-not-rerun column for: backlog, docs, .claude, .wolf and *.md only; scripts, bin and tests only; build.py, evaluate.py and .githooks; firmware, one component; shared code; web UI data files; after a pure restack; heavy mutant and convergence tests, followed by the evidence rules that never relax
- [x] #2 docs/guides/test-runner.md points to that table (one authoritative copy, no second copy that can drift) and states: --changed is recomputed against origin/dev after every rebase, never reused from before it, and is read on the files that really changed (banner-only version churn selects 388 of 533 test files, the audit's measurement, so a selection made on banner churn is not a selection)
- [x] #3 The full-sweep rule is written once: the developer runs the full sweep once, on the final rebased head, when shared code changed; intermediate lane commits run only the targeted red/green test plus evaluate.py --quick; docs and task-file-only changes run none
- [x] #4 The stale lines of pr-checklist.md (13-15, 46, 77, 78 at origin/dev 05b7604a3) no longer tell dev agents to build ESP8266 or run python build.py: they name build.bat and ./build.sh, ESP8266 wording stays only where it is marked as the 1.x line; evidence: grep -n 'python build.py\|ESP8266' docs/guides/pr-checklist.md before and after, quoted
- [x] #5 The instruction gates and evaluate.py --quick show no new FAIL.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan 2026-12-10 (otgw-docs). Docs only; no hook, gate or script changes. Read-only facts opened at origin/dev ef2a6edd0 before this plan was written.
1. Open docs/guides/pr-checklist.md and docs/guides/test-runner.md in full. Open lines 13-15, 46, 77, 78 of pr-checklist.md (stale ESP8266 / python build.py wording named in AC4) and the --changed section of test-runner.md (about line 30). Quote each stale line in the task notes before changing it.
2. Write ONE change-type table in pr-checklist.md, columns: change type | must run | must NOT rerun. Rows (source: audit plan opt_plan.md section 3): backlog, docs, .claude, .wolf and *.md only; scripts, bin and tests only; build.py, evaluate.py and .githooks; firmware, one component; shared code; web UI data files; after a pure restack; heavy mutant and convergence runs. Every cell names a real command (python scripts/run_tests.py with its flag, python evaluate.py --quick, build.bat) taken from the existing guides, not invented.
3. State the full-sweep rule once, in that table's notes: full sweep once, on the final rebased head, only when shared code changed; intermediate lane commits run the targeted red/green test plus evaluate.py --quick; docs and task-file-only changes run none. State that the evidence rules of CLAUDE.md (red on old code, green on the fix, ledger lines) never relax.
4. test-runner.md: replace any second copy of the table by a pointer to pr-checklist.md; add that --changed is recomputed against origin/dev after every rebase and never reused from before it, and that banner-only version churn selects a large share of the test files (audit figure 388 of 533, labelled as the audit's number, re-measure before quoting it as fact).
5. Fix the four stale lines: name build.bat and ./build.sh, keep ESP8266 wording only where it is explicitly the 1.x line.
6. Verify (evidence for AC4 and AC5): grep -n 'python build.py\|ESP8266' docs/guides/pr-checklist.md before and after; python evaluate.py --quick and python scripts/run_tests.py --changed (docs-only, so expected to select few or no tests), counts quoted. Run them only when the coordinator reports commit charge below the 82 % limit.
7. Not verified by this task: that the must-run column catches every regression class; it is the audit's reading, to be tuned with field experience (say so in the Final Summary).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).

2026-12-31 12:52 assigned to Claude-docs as light docs work (after TASK-2967).

2026-12-31 (Claude-docs) Docs only, two files: docs/guides/pr-checklist.md and docs/guides/test-runner.md. No hook, gate or script changed.

AC1: section 'What to run, and what not to run again' in pr-checklist.md, eight rows, then the evidence rules that never relax. AC2: test-runner.md points to it and states that --changed is made again after every rebase and is read on the files that really changed. The audit figure of 388 of 533 is replaced by a new measurement: on commit 668b6a48b 77 changed files select 538 of 795 test files, the 55 files with only a changed version line select 475, the other 22 select 204; on 23119548f this is 532, 517 (60 files) and 65.

AC3: the rule is in pr-checklist.md. The audit plan is older than Robert's decision 'One round per candidate' (2026-12-24): one full run per candidate, on the final commit. The text follows that decision and says that it wins when the two differ.

AC4, grep -n 'python build.py|ESP8266' docs/guides/pr-checklist.md. Before: lines 13, 15, 48, 75, 79, 80. After: lines 18, 105 and 110, all three marked as the 1.x line. Also corrected: the gzip item (nothing appears in data/) and prepare_gzip_assets, a function that no longer exists (now stage_data_dir).

AC5 stays open. python evaluate.py --quick: rc 0, 0 failed, health 98.4 %. python scripts/ci_instruction_gates.py tests: rc 0. test_run_tests_skip_report and test_run_tests_classify: OK. python scripts/run_tests.py --changed was only listed, not run: it ignores docs, finds nothing and then selects the full suite of 795 files, which is the double work that this task writes down as not to do. Proposal for the text of AC5: 'the instruction gates and evaluate.py --quick show no new FAIL'.

Possible follow-up, not made here: let run_tests.py --changed run nothing, with a clear line, when only ignored paths changed. Not verified: that the must-run column catches every kind of regression; it is the reading of the audit, to be adjusted with experience.

2026-12-31 13:59 landed 25de0f0cc; AC5 changed per Claude-docs (run_tests.py --changed would pick all 795 files for docs-only; only listed).
<!-- SECTION:NOTES:END -->
