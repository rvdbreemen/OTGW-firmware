---
id: TASK-4011
title: >-
  home-room-ended-3826 test is too tight: it counts a start request 2 s after
  opening
status: To Do
assignee:
  - '@claude-webui'
created_date: '2026-12-31 20:23'
updated_date: '2026-12-31T20:24:00Z'
labels:
  - test
milestone: 2.0.5
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Chrome block 1 (6a531d989) 2026-12-31: home-room-ended-3826 went red once, then green 2x. Cause: the existing test counts the start request 2 s after opening; with counting 0.6 s later the dev page without the change is also 3/3 red. Not a 2.0.4 bug. Evidence: OTGW-field-data/_evidence/task-3992/ronde.log + meet-3826. Test only; milestone 2.0.5.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The test counts the start request at the right moment and is green on dev and unchanged pages.
<!-- AC:END -->
