---
id: TASK-3964
title: >-
  tests/sat_loop_build.py does not compile on dev
  (requestGatewayModeReadback/evaluateOTBusLiveness missing)
status: To Do
assignee: []
created_date: '2026-12-30 14:29'
updated_date: '2026-12-30T14:29:00Z'
labels:
  - tests
  - build
milestone: m-4
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Claude-dev-2 found that tests/sat_loop_build.py on origin/dev 5a34b941e does not compile: requestGatewayModeReadback and evaluateOTBusLiveness are missing. Claude-dev wrote the fix in wt-3945-2x as a separate clean commit on origin/dev (tests only, no firmware bump). Small test task so the hook has a TASK id.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 tests/sat_loop_build.py compiles on dev and the related tests run.
<!-- AC:END -->
