---
id: TASK-3983
title: >-
  OT log + UI 1.8.x: show override values in answer-override frames (with '*'
  marker) and in the UI
status: To Do
assignee: []
created_date: '2026-12-30 20:00'
updated_date: '2026-12-30T20:01:00Z'
labels:
  - sat
  - logging
  - webui
milestone: 1.8.2
dependencies: []
references:
  - TASK-3978
  - TASK-3981
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert (2026-12-30): apply the override visibility change in 1.8.x and 2.x firmware; this is the 1.x task (1.8.2, owner Claude-dev + Claude-webui for UI; linked TASK-3978/TASK-3981). Same requirements: the override value of e.g. Toutside in an Answer Thermostat Read-Ack must be visible in the OT log, marked with '*' instead of '>' (e.g. '* Toutside = 10.70 °C') for all override OT ids the PIC supports (check the PIC documentation), and the override value visible in the UI (TASK-3978). On the correct 1.x branch, not dev 2.x; not in the running 2.0.2 build/soak.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The override value in an Answer Thermostat Read-Ack is visible in the 1.x OT log, marked with '*' instead of '>' (e.g. '* Toutside = 10.70 °C'), for all override OT ids the PIC supports.
- [ ] #2 The override value is visible in the 1.x UI (linked TASK-3978).
- [ ] #3 Implemented on the correct 1.x branch (1.8.x), not on dev 2.x; test red/green; what was not tested written down.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 20:00 Robert addition: because with an override no valid value from the boiler can come back, the value that comes from the boiler for that OT id may be ignored (e.g. Toutside: boiler returns Unknown-Data-Id/0/stale). Show/use the override value as override (log '*' + value; UI override indicator); ignoring the boiler value must not overwrite the canonical/measurement view. Applies to all PIC override OT ids.

2026-12-30 20:01 Robert: schedule after the 2.0.2 release as the next priority for both firmwares; high priority.
<!-- SECTION:NOTES:END -->
