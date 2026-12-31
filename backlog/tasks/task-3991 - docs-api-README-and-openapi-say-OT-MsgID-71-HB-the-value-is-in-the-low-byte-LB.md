---
id: TASK-3991
title: >-
  docs/api README and openapi say OT MsgID 71 HB; the value is in the low byte
  (LB)
status: In Progress
assignee:
  - '@claude-docs'
created_date: '2026-12-31 05:39'
updated_date: '2026-12-31T07:33:00Z'
labels:
  - bug
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Claude-dev (2026-12-31). docs/api/README.md (vent_setpoint) and docs/api/openapi.yaml say 'OT MsgID 71 HB'. The value is in the low byte: OpenTherm specification 4.2, PIC 6.8, TASK-1831. Change HB to LB in both files (docs only, no firmware).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 docs/api/README.md and docs/api/openapi.yaml describe MsgID 71 as LB (low byte), matching OpenTherm 4.2 / PIC 6.8 / TASK-1831.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 07:32 assigned to Claude-docs as light docs work.
<!-- SECTION:NOTES:END -->
