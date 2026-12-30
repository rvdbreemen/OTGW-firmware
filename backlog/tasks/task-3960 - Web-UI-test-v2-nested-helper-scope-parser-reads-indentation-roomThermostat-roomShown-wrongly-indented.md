---
id: TASK-3960
title: >-
  Web UI test v2-nested-helper-scope: parser reads indentation;
  roomThermostat/roomShown wrongly indented
status: To Do
assignee: []
created_date: '2026-12-30 14:04'
labels:
  - bug
  - webui
  - tests
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Test v2-nested-helper-scope is red: the parser reads indentation and roomThermostat/roomShown are wrongly indented (the parser test itself is green). Noted by Claude-webui. Fix the indentation or the parser.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 v2-nested-helper-scope is green on dev; evaluate.py --quick green.
<!-- AC:END -->
