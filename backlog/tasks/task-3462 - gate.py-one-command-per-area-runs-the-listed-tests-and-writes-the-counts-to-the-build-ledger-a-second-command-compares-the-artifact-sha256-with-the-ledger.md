---
id: TASK-3462
title: >-
  gate.py: one command per area runs the listed tests and writes the counts to
  the build ledger; a second command compares the artifact sha256 with the
  ledger
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-16T12:20:00Z'
updated_date: '2026-12-25T20:16:05Z'
field_updated_at:
  content: '2026-12-25T20:16:05.889Z'
labels:
  - ci
milestone: 2.1.0
dependencies: []
priority: high
ordinal: 1372000
workflow_history:
  - at: '2026-12-25T17:25:52Z'
    checked: {ac: [1]}
  - at: '2026-12-25T17:28:22Z'
    unchecked: {ac: [1]}
  - at: '2026-12-25T20:16:05Z'
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Today the list of which tests to run before a push is prose, and the gates are run by hand (pipeline analysis 2026-12-16, step 3 and 'What does not' item 3): one seam-test gap of 2026-12-16 was missed (the restart_quiet and ot_loss stubs) and the full sweep was first started on a tip that was not final and aborted. Facts from the analysis: 73 test_otd_* files (486 tests), all test_sat_* run one at a time, evaluate.py --quick 114 checks (otgw-dev's counts), 522 test files in the full suite. Robert approved this on 2026-12-16 as proposal C, interactive, relayed by the coordinator. Existing pieces to reuse first, not replace: scripts/run_tests.py and scripts/buildledger.py (both on origin/dev; there is no scripts/gate.py yet). This task creates no code; it is the plan with evidence rules for the developer.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 scripts/gate.py has the areas sat, otd, webui and full. Each runs its listed tests ONE AT A TIME (no parallel jobs for sat and otd), prints one result per file and a total, and exits non-zero on any failure. The list per area lives in code, and a test fails when a tests/ file belongs to no area and is not marked unlisted on purpose.
- [ ] #2 Each run appends one line to the build ledger OTGW-field-data/_builds/<build>.md through scripts/buildledger.py: area, passed, failed, skipped, the git sha it ran on and whether the tree was dirty. Evidence: the ledger lines of one real run per area.
- [x] #3 gate.py refuses to run the full area on a dirty tree, and says which sha it ran on, so the 2026-12-16 case (sweep started on a tip that was not final) is visible in the ledger line; this refusal is a proposal of this plan, not a decision of Robert, and the developer may replace it with a lighter rule if it is shown to get in the way.
- [x] #4 A second command (for example gate.py artifact <file>) computes the sha256 of a build artifact and compares it with the sha256 in the ledger of that build; exit non-zero on mismatch. Red case: an artifact of a different build than the ledger names; green case: the artifact the ledger names. Evidence: both runs with exit codes.
- [x] #5 Red case for the seam-test gap of 2026-12-16: reproduce the gap (the restart_quiet and ot_loss stubs; the details come from the coordinator and otgw-dev, they are not in this task) so that gate.py sat or gate.py otd fails on it, then show it green after the stubs exist. A host test that re-implements the code under test proves nothing: say so in the evidence if that is the case.
- [ ] #6 The Final Summary states what was NOT verified (for example the time a full run takes on the laptop, areas beyond sat, otd, webui and full) and names the follow-up task id or none.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-19, PR 733: after merging origin/dev, tests/test_gate.py test_every_tracked_test_file_belongs_to_an_area_or_a_listed_family failed (1 failed, 14 passed) on eleven test files that landed on dev after 2026-12-16 (families bump diyless efuse n8r8 openapi orphan pr ps psramhold rbp status; none is a sat, otd or webui test, checked from each file's docstring). Added them to FULL_ONLY_FAMILIES on purpose; test_gate.py and test_push_hygiene.py: 31 passed.

PR 733 merged into dev as 5bda4fddd7 on Robert's ask "PR 733 mergen" (interactive, 21:01 UTC 2026-12-19); CI on head 8b64eb18d1 all green (esp32-combo build, CodeQL, evaluate --quick, push hygiene, claude-review). The open ACs stay open; the task stays In Progress.

2026-12-22 otgw-docs: AC1 gap rechecked on origin/dev: 605 test files, 15 unclassified before the held commit; with the held families (boot eth link hourly restack hostcc) 6 remained (ledger_backup, pad_capture_gate_3651, protected_push, rule_change, wolf_buglog_hook, worktree_report); with ledger pad protected rule wolf worktree added: 0 (gate.classify over every tests/test_*.py). The tests/test_gate.py run itself is still pending: it waits for the running build to end.

2026-12-22 otgw-dev: evidence copied from lane/ci-hygiene-3460 (3ec89e656 and 8cb249799 of 16 and 17 December); that lane never landed, so these notes were missing on dev. scripts/gate.py on dev differs from the tested version (e6432e417) only in the list of test families, 4 lines. AC3: full on a dirty tree exits 2, writes no ledger line and names the sha. AC4: artifact of the named build exit 0, artifact of another build exit 1 MISMATCH, no ledger exit 2.

AC5, the gap of 2026-12-16 on the real files: gate.py sat with --only test_sat_restart_quiet.py and --only test_sat_ot_loss.py exits 1 on b9a916933 (both files fail, 21 and 7 tests) and exits 0 on the test-only fix e4df4c755 (45 tests OK). This shows that the gate sees red files, not that somebody runs it before a push.

Still open: AC1, because the run of tests/test_gate.py after the last family change is not recorded here yet. AC2, because no ledger line of a real run per area exists: the gate.py runs on the final tip of the integrated build give those. AC6: the summary text exists in 8cb249799 and is written here when AC1 and AC2 are done.

Milestone 2.0.0 to 2.1.0. Robert, interactive, read back 00:08 on 2026-12-24 by the coordinator: "Ja, alle negen (Recommended)", for TASK-3126, 3142 and 3385 to 2.0.1 and TASK-3448, 3462, 3500, 3616, 3645 and 3646 to 2.1.0. Status and criteria unchanged.

2026-12-25 otgw-docs, evidence opened and read back. #1: tests/test_gate.py, 15 of 15 (OTGW-field-data/_evidence/triage-1413/gate_dev_green.log, 18:24). It shows that files of sat never overlap, also when more jobs are asked, that a failing file gives a non-zero exit and is named, and that a test file without an area is found. That last check was red before this commit: tests/test_statistics_share_3835.py of beta.876 belonged to no area. The family "statistics" is now in the list for full (gate_dev_red.log).
Open: #2 (a real run of each area with its ledger line) and #6 (the Final Summary).

2026-12-25 18:28 otgw-docs, correction: the tick on #1 is taken back. The test shows "one at a time" only for sat; the criterion also asks it for otd. The test is extended to otd, and a run on a copy of gate.py in which otd may run in parallel must be red. #1 is ticked again when both runs are there.

2026-12-25 otgw-docs, evidence opened and read back. #1: tests/test_gate.py, 16 of 16 green on 2026-12-25 between 21:11 and 21:13. test_sat_and_otd_never_overlap_files_even_with_jobs runs the sat and the otd area with more than one job and finds no two files at the same time. Red on a copy of gate.py in which otd may run in parallel: "two otd files ran at the same time", 1 failure of the 9 area tests. A positive control shows that the check sees an overlap in the full area. Output: OTGW-field-data/_evidence/triage-1413/gate_otd_serial.log and gate_otd_serial_mutant.log (local). Still open: #2 and #6.
<!-- SECTION:NOTES:END -->
