---
id: TASK-3972
title: >-
  commit-msg gate: every commit must include the updated backlog task md for the
  tasks it names (Robert 2026-12-30)
status: Done
assignee: []
created_date: '2026-12-30 15:59'
updated_date: '2026-12-30T16:02:00Z'
labels:
  - tooling
  - gates
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's order (2026-12-30): every commit must update its backlog task md, for all agents. Extend .githooks/commit-msg: on top of Pass 2 (task file tracked/staged), every TASK-NNN named in the commit subject must have its task md added/modified/renamed in the same commit (git diff --cached --name-status -- backlog/tasks backlog/archive/tasks backlog/completed shows the task md as A/M/R); TASK ids only in the body: at least one task md A/M/R in the same commit; [no-task]/chore exemptions for docs/housekeeping stay. Clear error message with how to fix. Tests red/green (new test + existing test_commit_msg_*), .githooks/README.md, evaluate --quick. Commit with the task md in the same commit.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A commit subject naming TASK-NNN without an A/M/R task md in the same commit is rejected with a clear message.
- [x] #2 A body-only TASK-NNN reference needs at least one A/M/R task md in the same commit; [no-task]/chore exemptions still work.
- [x] #3 New test red on the old hook and green on the new; existing test_commit_msg_* green; .githooks/README.md updated; evaluate.py --quick 0 failed.
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Implemented: .githooks/commit-msg Pass 3 requires the task md of every TASK-NNN in the subject to be A/M/R in the same commit (and at least one task md A/M/R for a body-only reference); [no-task]/chore exemptions stay. New test tests/test_commit_msg_task_updated.py: 6/6 on the new hook, 6 failures on the old hook; existing test_commit_msg_* 8 passed; evaluate.py --quick 0 failed. .githooks/README.md updated. Landed b96ce982b.
<!-- SECTION:FINAL_SUMMARY:END -->
