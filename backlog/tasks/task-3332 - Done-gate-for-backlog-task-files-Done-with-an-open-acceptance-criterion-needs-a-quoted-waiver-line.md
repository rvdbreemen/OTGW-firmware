---
id: TASK-3332
title: >-
  Done gate for backlog task files: Done with an open acceptance criterion needs
  a quoted waiver line
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-09T06:04:45Z'
updated_date: '2026-12-09T06:44:58Z'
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
<!-- SECTION:NOTES:END -->
