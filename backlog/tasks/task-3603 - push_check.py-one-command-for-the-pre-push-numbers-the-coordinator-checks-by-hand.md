---
id: TASK-3603
title: >-
  push_check.py: one command for the pre-push numbers the coordinator checks by
  hand
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-20T09:58:10Z'
labels:
  - tooling
  - tests
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3600000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
One command that does what the coordinator now checks by hand before a push GO: fetch, left-right count against origin/dev, diff stat, counts of added lines with a dash, an IPv4 address, a unit id or a local path, gitlinks, src or tests files in docs commits, and a flag for paths outside backlog/tasks. Output is one verdict line plus the numbers; exit code 0 or 1. It imports scripts/check_push_gate.py and does not copy its logic. It supports the coordinator and never replaces judgement.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 push_check.py prints one verdict line plus the numbers and exits 0 on a clean commit and 1 on a commit with a finding
- [ ] #2 A deliberately wrong commit (dash, IPv4, gitlink, src file in a docs commit, path outside backlog/tasks) makes it fail, and a clean commit passes; shown red then green
- [ ] #3 A run over the last 200 commits gives no false positive beyond the known history findings of check_push_gate.py --last 200
- [ ] #4 The script imports the logic of scripts/check_push_gate.py and a test fails when it carries its own copy of the patterns
<!-- AC:END -->
