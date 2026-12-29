---
id: TASK-3923
title: >-
  Bump hook and author commits from a PR: three PR #750 commits reached dev
  without their own prerelease bump
status: To Do
assignee:
  - '@otgw-docs'
created_date: '2026-12-28T18:47:23Z'
labels:
  - tooling
  - docs
milestone: 2.0.0
dependencies: []
priority: low
type: task
ordinal: 3878000
workflow_history:
  - at: '2026-12-28T18:47:29Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On the RC5 push (2026-12-28, release commit 78ab0e56e) the push to origin/dev used OTGW_BUMP_HOOK_DISABLE=1 for the three commits of the PR #750 author (TASK-3627, TASK-3852): they carry a version-related change but no prerelease bump of their own, so the bump hook would refuse them. All other gates were green. Decide whether the hook or the landing flow (the lane that merges a PR) must cover author commits: either the hook accepts a documented exemption carried by the landing commit, or the landing flow states how author commits are bumped before the merge. A .githooks change needs a tooling slot from the coordinator, is first shown red on a deliberately wrong case and then run over the last 200 commits of origin/dev for false positives.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The RC5 push with OTGW_BUMP_HOOK_DISABLE=1 is recorded (task TASK-3922, ledger and _comms) with exactly which commits it covered
- [ ] #2 A decision is recorded: the hook covers PR author commits, or the landing lane bumps or rewords them before the merge
- [ ] #3 If .githooks changes: red on a deliberately wrong throwaway repo, then green, plus a false-positive run over the last 200 commits of origin/dev
<!-- AC:END -->
