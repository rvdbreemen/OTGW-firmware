---
id: TASK-3960
title: >-
  Web UI test v2-nested-helper-scope: parser reads indentation;
  roomThermostat/roomShown wrongly indented
status: Done
assignee: []
created_date: '2026-12-30 14:04'
updated_date: '2026-12-31T08:36:00Z'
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
- [x] #1 v2-nested-helper-scope is green on dev; evaluate.py --quick green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 08:35 verified by Claude-webui: done in 67586b3ea (2.0.2-beta.9); v2-nested-helper-scope 2/2 green on origin/dev page. Closed.
<!-- SECTION:NOTES:END -->
