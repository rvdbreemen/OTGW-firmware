---
id: TASK-3782
title: >-
  Settings: refuse an invalid value for a whole-number setting instead of
  storing 0 or the minimum
status: To Do
assignee: []
created_date: '2026-12-23T18:34:17Z'
labels:
  - firmware
  - rest
  - settings
milestone: 2.0.0
dependencies: []
priority: medium
type: bug
ordinal: 3741000
workflow_history:
  - at: '2026-12-23T18:36:33Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:29: "Ja, taak in 2.0.0 (Recommended)". settingStuff.ino uses atoi(newValue) on about 40 lines (for example 1082, 1140, 1217); atoi gives 0 for text. Same silent failure as TASK-3733 for decimals. After TASK-3733; RC2 does not wait for it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Empty text, letters and a trailing remainder are refused with an error through REST, and the old value stays; red on the old code, green on the fix
- [ ] #2 Values that are accepted today and are valid whole numbers stay accepted, stored settings load unchanged
- [ ] #3 API docs and CHANGELOG describe the error
<!-- AC:END -->
