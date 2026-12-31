---
id: TASK-4005
title: run_tests.py --changed with docs only should pick no tests instead of all 795
status: In Progress
assignee:
  - '@claude-docs'
created_date: '2026-12-31 14:00'
updated_date: '2026-12-31T15:08:00Z'
labels:
  - tests
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From TASK-3389 (2026-12-31): run_tests.py --changed with only docs changed finds nothing and then selects all 795 test files, the double work the task removes. Fix --changed to pick no tests for docs-only changes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 run_tests.py --changed with only docs changes runs no tests.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 15:07 assigned to Claude-docs (light tests work); she is free.
<!-- SECTION:NOTES:END -->
