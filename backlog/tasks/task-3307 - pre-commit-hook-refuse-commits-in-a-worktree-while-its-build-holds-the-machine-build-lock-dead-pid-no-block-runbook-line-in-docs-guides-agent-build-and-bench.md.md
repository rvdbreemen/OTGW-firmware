---
id: TASK-3307
title: >-
  pre-commit hook: refuse commits in a worktree while its build holds the
  machine build lock (dead pid = no block); runbook line in
  docs/guides/agent-build-and-bench.md
status: To Do
assignee: []
created_date: '2026-12-07T06:15:54Z'
updated_date: '2026-12-22T12:01:16Z'
labels:
  - process
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1278000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From the daily retro 2026-12-07 finding 2 (OTGW-field-data/_retro/2026-12-07.md). A build of beta.566 failed with 'version.h changed while the build ran' because task files were committed in the same worktree during the build: the githash compiled into the app is HEAD at compile time (build.py:748-777, verify_app_version_string, TASK-1976), so any commit changes it. One full esp32-combo build was wasted and the bench request had to be redone on a new hash. Scope: hook and runbook only.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The pre-commit hook reads the machine build lock (OTGW-build/build.lock, build.py:3295-3298) and refuses a commit in a worktree whose project directory holds the lock, with a message telling to commit after BUILD END
- [ ] #2 A lock whose pid is dead does not block, as acquire_build_lock already treats it
- [ ] #3 Evidence quoted in the task notes: a commit refused while a build runs in that worktree, the same commit passing after the build ended or was stopped, and a commit in another worktree passing during the build
- [ ] #4 docs/guides/agent-build-and-bench.md gets one line: no git commit, checkout, stash or rebase in a worktree while its build runs, write task notes after BUILD END
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
