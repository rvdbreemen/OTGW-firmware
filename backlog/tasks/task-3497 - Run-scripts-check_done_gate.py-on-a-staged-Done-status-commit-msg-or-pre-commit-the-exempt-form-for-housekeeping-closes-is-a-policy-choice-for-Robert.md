---
id: TASK-3497
title: >-
  Run scripts/check_done_gate.py on a staged Done status (commit-msg or
  pre-commit); the exempt form for housekeeping closes is a policy choice for
  Robert
status: Done
assignee:
  - '@claude'
created_date: '2026-12-17T05:59:51Z'
updated_date: '2026-12-17T13:03:02Z'
labels:
  - process
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1404000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source: retro OTGW-field-data/_retro/2026-12-17.md finding 5. The waiver form drifted because the form is checked only when someone runs the scan. Evidence in the retro: 1c848113e (21:17, TASK-3173 waiver lines in the done-gate format, one per AC), 6f811d769 (21:11, 3173 closed Done first, so Done preceded the form fix), 45f79afd1 (02:42, form-correct lines for 3416, 1740, 3210, 3299, 3299.1, with done-gate scan counts), coordinator transcript 21e6e107 line 116740 on the 14 housekeeping closes; scripts/check_done_gate.py exists on origin/dev. Cost: about four commits and a coordinator proposal for what should have been one; risk: a task Done on the board without evidence. Proposal: commit-msg or pre-commit runs check_done_gate.py on staged backlog/tasks/*.md whose status becomes Done and refuses a waiver line that is not in the form. POLICY CHOICE, not decided here: an explicit 'Superseded:' exempt form for housekeeping closes. With it, closing superseded tasks is faster but an unticked AC can hide; without it, every close needs a waiver line per open AC. The coordinator puts this to Robert as one question (his delegation of 2026-12-16 22:33 applies only if the coordinator applies it; I do not decide it); the hook part does not wait for it. Retro estimate: 1 to 2 hours. Owner: poc-dev. No src change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Hook: a staged task file whose status changes to Done and that holds an open AC with an old-form waiver line is refused with the line quoted; red on the old hook, green with a form-correct line
- [x] #2 A staged Done status with every AC ticked passes; a staged edit that does not change the status to Done does not run the check; the runs are shown
- [x] #3 The exempt 'Superseded:' form is implemented only after Robert's own sentence on it is quoted in the task notes (DM id or interactive HH:MM); until then the hook has no exempt form and the notes say so
- [x] #4 python scripts/run_tests.py shows no new failure; the Final Summary names what was not verified
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-17 09:42 claimed by otgw-poc-dev. Plan per coordinator GO: step 1 quote near-miss Waiver lines; step 2 narrow Superseded form (Robert approved as A ja, DM 1583012354218532888, relayed by the coordinator; earlier reading of Ja. DM 1583012071426232362 0744 as interpretation); step 3 guide plus live-hook scratch-repo test. ENFORCE stays False.

2026-12-17 (otgw-poc-dev): finding: the hook already existed (.githooks/pre-commit step 1c, TASK-3332) and tests/test_done_gate.py (12 tests) already covered refuse and pass cases for a staged Done; this task adds the missing parts. Step 1: scripts/check_done_gate.py quotes every line that starts with `Waiver AC` and does not match the form (`line not accepted`). Step 2: the narrow `Superseded AC<N>: TASK-<id> | <hash> | <reason>` form. AC3 sentence: Robert approved the narrow form as "A ja" (DM 1583012354218532888, relayed by the coordinator; his earlier "Ja.", DM 1583012071426232362 at 07:44, was read by the coordinator as yes to question A, interpretation). Tightening by the coordinator: replacement task file must exist with status Done or In Review; a hash must be an ancestor of HEAD; `SUPERSEDED ACn by <ref>` is printed in every mode; when every open AC is superseded the Final Summary must name each replacement. ENFORCE stays False (WARN), not switched.

Evidence: tests/test_done_gate_3497.py (new, 12 tests, runs the real pre-commit in a scratch repo) OK on the new script; with GATE_SCRIPT = the old script from origin/dev: Ran 12, FAILED (failures=9) (quoted line missing, every Superseded case), so red then green. Also green: test_done_gate 12, test_done_gate_waiver_form 10, test_backlog_task_id_check 7, test_commit_msg_hook_text 2, test_commit_msg_register_pointer 4 (run_tests.py -j1, passed 6 files, failed 0); python evaluate.py --quick exit 0, 113 checks, 106 passed, 0 failed, health 100 percent. Docs: docs/guides/backlog-cli.md (Done gate) names both changes.

WARN count for the TASK-3416 check, measured 2026-12-17 on this tree with the new script over backlog/tasks: 834 task files with status Done; 129 of them have an open AC and no waiver or Superseded line (a count of a today's state, not a gate refusal: the gate only judges a task at its transition to Done).

NOT verified: a real commit in the main tree through the live hook (the tests use a scratch repo with the same hook and script); the full run_tests.py sweep was not run (diff touches only scripts, tests, docs; coordinator decision for such diffs); no commit has yet used the Superseded form for real.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Sweep evidence (AC4): full python scripts/run_tests.py -j 2 on a fresh worktree at origin/dev ef2ac90fd, run sweep_ef2ac90fd_2026-12-17, 2026-12-17 12:27 to 13:59: files 572, passed 570, failed 0, timeout 0, skipped 2 (test_sat_classifier_parity, test_stream_real_cbuf), 5544.7 s. tests/test_done_gate_3497.py ran in it: 12 tests PASS.

Not shown: no unit or bench run; the live pre-commit hook was not exercised by a real Done commit beyond the host tests; red-on-old was shown earlier in this task, not re-run in the sweep. Code: tooling, no beta.

Limit of the sweep evidence: the run base ef2ac90fd does NOT contain the TASK-3269 src change (0811b1800); no red-on-old, no live-hook push, no unit run, host only.
<!-- SECTION:FINAL_SUMMARY:END -->
