---
id: TASK-3332
title: >-
  Done gate for backlog task files: Done with an open acceptance criterion needs
  a quoted waiver line
status: Done
assignee:
  - '@claude'
created_date: '2026-12-09T06:04:45Z'
updated_date: '2026-12-09T23:35:16Z'
labels:
  - process
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1297000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source: OTGW-field-data/_retro/2026-12-09.md finding 2 (16 tasks reopened on 7 Dec, 17 of 41 close proposals refuted, commit 5881e7974 ticked TASK-3282 AC6 and AC7 on a coordinator order with the literal text unmet). No hook or script checks a Done transition: .githooks has commit-msg, post-checkout, pre-commit and pre-push and none mentions Done or AC state. Proposal: scripts/check_done_gate.py, called from .githooks/pre-commit when backlog/tasks/*.md is staged: if the diff sets status to Done and any '- [ ]' AC remains, the file must hold a line 'Waiver (Robert, DM <id> | interactive HH:MM): "<quote>"' that names that AC number; otherwise refuse and list the open ACs. Soft WARN when an AC is ticked in the same diff without a note line citing evidence. Document the exact line format in docs/guides/backlog-cli.md. Scope: coordinator-own hook. No implementation in this task creation.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Red on the parent of 5881e7974 plus its diff with the ACs left unticked and Done set: the gate refuses and lists the open ACs
- [x] #2 Green on a task file that carries a waiver line naming each open AC number
- [x] #3 A host test runs the real script on staged task files: red on a copy without the check, green with it; run output quoted
- [x] #4 docs/guides/backlog-cli.md documents the waiver line format; pre-commit calls the script only when backlog/tasks/*.md is staged
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-09 07:4x otgw-docs: implemented in worktree wt-dg on origin/dev 56548a581, not pushed yet (waits for a gate slot). Files: scripts/check_done_gate.py (stdlib), .githooks/pre-commit block 1c (runs only when backlog/tasks/*.md is staged), tests/test_done_gate.py (11 tests, real hook and real script in a scratch repo), docs/guides/backlog-cli.md section 'Done gate (task files)'.

Deviation from the retro text, agreed with the coordinator 07:22: the waiver line carries the AC number: 'Waiver AC<N> (Robert, DM <id> | interactive HH:MM): "<quote>"' (the retro format had no place for it). Mode is WARN (ENFORCE = False in the script, prints the list, exit 0); switching to refuse is one line and needs the coordinator's OK. The same decision as TASK-3331.

Known gap, out of scope (coordinator 07:22): a task whose ACs are all ticked can go to Done without a Final Summary; the gate does not check that (test_all_acs_ticked_passes_even_without_a_final_summary pins it). The gate checks the format of a waiver line, not whether the quote is Robert's; reviewers read the quote (said in backlog-cli.md).

Evidence 2026-12-09: (1) RED, hook of origin/dev (no block 1c) with the script present: python tests/test_done_gate.py -> Ran 11, FAILED (failures=6): test_done_with_open_acs_is_refused_and_lists_them, test_warn_mode_prints_the_same_list_and_lets_the_commit_through, test_one_waiver_missing_is_refused_and_names_that_ac, test_a_malformed_waiver_does_not_count, test_a_new_task_file_that_is_created_done_is_checked, test_parent_of_5881e7974_with_done_and_open_acs_is_refused (the real TASK-3282 file from 5881e7974^, status set to Done, AC6 and AC7 open). (2) GREEN, new hook: Ran 11 tests in 180.462s, OK. (3) Mutants on the real script, each caught: unwaived() returns [] -> 6 failures; transition check dropped (a task already Done is checked again) -> 1 failure (test_a_task_that_was_already_done_is_not_blocked_by_a_notes_edit). (4) tests/test_prepush_bump_check.py, which runs the real pre-commit, Ran 15 OK. Not run: python evaluate.py --quick (no firmware file touched).

2026-12-09 07:5x otgw-docs, measurement of the gate on the history of origin/dev (a773b2629..56548a581), as the coordinator asked (07:46). Method: the real functions of scripts/check_done_gate.py (status_of, open_acs, waived_acs, unwaived) run on every task file of the last 50 commits that move a backlog/tasks file to Done (oldest 2026-12-04 21:55), one commit at a time, old text = the file at <commit>^ (a rename compared with its old path). NOT done this way: the command line of the script and the hook (those are covered by tests/test_done_gate.py); the verdict logic is the same function.

Result: 50 commits, 108 task files that went to Done, 43 flagged (40 %), in 7 of the 50 commits (14 %). 30 of the 43 sit in ONE commit (3ebfed930, the triage of 6 Dec). 65 task files were not flagged (every AC ticked, or a valid waiver line).

| Bucket | Tasks | What it is |
|---|---|---|
| A. Right catch, proven later | 11 | Done with open ACs and no waiver, and the task is In Review now: TASK-2904, 3105, 3133, 3143, 3146, 3151, 3263, 3265, 3266, 3271 (from 3ebfed930) and TASK-3250 (c369250a5) |
| B. Right by the rule, close not judged | 20 | Rest of 3ebfed930, still Done: Robert's blanket instruction of 6 Dec is quoted in prose, no waiver line per AC. The gate would have asked for one per open AC. I did not judge whether each close was right |
| C. Waiver exists, wrong format | 9 | Robert's waiver is quoted in the notes or Final Summary but not as a line: TASK-2901, 2903, 2949.1, 2949.3, 3091, 3128, 3130 (d3f144a5d), TASK-2980 (c369250a5), TASK-1349 (b66bc1dc0). Fix is one line per AC |
| D. Closed as obsolete, duplicate or dropped | 3 | TASK-3046 (duplicate of 2984), TASK-1974 (dropped), TASK-3018 (obsolete, the coordinator's OK 2026-12-04 15:28, not Robert's). ACs are moot. Open question for Robert: does an AC that is moot need his waiver, or is another status wanted |

False alarms: bucket C = 9 of 43 = 21 % are format false alarms; with bucket D (policy question) 12 of 43 = 28 %. Confirmed true alarms: bucket A = 11 of 43 = 26 %. Bucket B = 20 of 43 = 47 % cannot be called either way from the files. So the false-alarm rate is at most 28 % of the flagged and 11 % of all 108 Done transitions (12 of 108), the confirmed-right rate is at least 26 % of the flagged. One batch commit dominates: without 3ebfed930 it is 13 flagged of 75 transitions (17 %; 3ebfed930 itself has 33 transitions, 30 flagged), of which A 1, C 9, D 3.

A bug found by this measurement and fixed: the first run flagged 7 tasks in 29b123e74 (my own title rename of seven Done tasks) because a renamed file has no version in HEAD under its new path. The gate now compares a rename with its old path (staged_task_changes, git diff --name-status -M); test_renaming_a_task_that_was_already_done_is_not_a_transition is red on the script without that and green with it. After the fix no rename is flagged.

Reading for WARN to enforce after a week: the format false alarms (bucket C) are avoided by writing the waiver line when the waiver is given, one line per AC; no agent had a way to know the format before today, so the first week measures the format as much as the habit. Not known: how many of bucket B were wrongly closed (the reopen rate of the 3ebfed930 triage is 10 of 30 = 33 %). Not measured: the history before 2026-12-04, and the ticked-but-without-evidence case (the gate does not look at it).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done gate for backlog task files, WARN mode. On origin/dev since 231ef3fe9 (ec02d3980 gate, f3785f2a8 rename fix and history measurement, 231ef3fe9 register pointer). Pre-commit block 1c runs scripts/check_done_gate.py when a staged backlog/tasks/*.md file goes to Done (status Done now, not Done in HEAD; a new file counts as not Done, a renamed file is compared with its old path). A task that goes to Done with an AC in the AC block still open and no waiver line `Waiver AC<N> (Robert, DM <id> | interactive HH:MM): "<quote>"` is listed on stderr as [done-gate]. ENFORCE = False: the gate warns and lets the commit through; switching to enforce needs the coordinator's OK after a week of WARN (coordinator, 2026-12-09 08:00). No bypass variable; OTGW_DONE_GATE=enforce exists only for the tests.

Evidence per AC (all from tests/test_done_gate.py, which runs the real pre-commit and the real script in a scratch repo):
AC1 (red on the parent of 5881e7974 with Done set and ACs open): test_parent_of_5881e7974_with_done_and_open_acs_is_refused takes the real TASK-3282 file from 5881e7974^, sets it Done with AC6 and AC7 open: refused, both listed. Plus test_done_with_open_acs_is_refused_and_lists_them.
AC2 (green with a waiver line per open AC): test_a_waiver_line_per_open_ac_lets_it_through passes; test_one_waiver_missing_is_refused_and_names_that_ac and test_a_malformed_waiver_does_not_count show a missing or malformed line does not pass.
AC3 (host test on the real script, red without the check, green with): against the old pre-commit without block 1c, 6 of 11 tests failed (red); with it 12 of 12 OK on the pushed HEAD 231ef3fe9, 211 s. Mutants: unwaived() returning [] gives 6 failures; dropping the transition check gives 1. tests/test_prepush_bump_check.py 15 OK.
AC4 (documented; pre-commit calls the script only when a task file is staged): docs/guides/backlog-cli.md, section "Done gate (task files)". test_a_commit_without_task_files_runs_no_check shows no call without staged task files.
WARN-only proof for every session: test_warn_mode_prints_the_same_list_and_lets_the_commit_through ... ok.

Measured on the history of origin/dev (note in this task, 2026-12-09 07:5x): 50 commits, 108 Done transitions, 43 flagged (40 %): 11 right and proven later (now In Review), 20 right by the rule but the close not judged, 9 format false alarms (Robert's waiver quoted but not as a line, 21 % of the flagged), 3 moot-AC closes (28 % with those). The measurement found a rename false alarm (29b123e74), fixed with git diff -M and a red/green test.

NOT verified: the case "ticked without evidence" (the gate does not look at it); all ACs [x] but no Final Summary passes (pinned by a test); history before 2026-12-04; the CLI path under ENFORCE on real commits (only in the scratch repo). Open for Robert, through the coordinator: does a moot AC need a waiver, or another status. Follow-up: enforce after a week of WARN, needs the coordinator's OK.
<!-- SECTION:FINAL_SUMMARY:END -->
