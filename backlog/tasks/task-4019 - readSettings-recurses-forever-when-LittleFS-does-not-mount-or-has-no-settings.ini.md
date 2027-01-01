---
id: TASK-4019
title: >-
  readSettings() recurses forever when LittleFS does not mount or has no
  settings.ini
status: In Progress
assignee:
  - '@claude-dev'
created_date: '2027-01-01 01:21'
updated_date: '2027-01-01T17:01:00Z'
labels:
  - bug
milestone: 2.0.5
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Claude-architect 2026-01-01 01:18 (old, also in 2.0.3): readSettings() calls itself without end when LittleFS does not mount or is full without settings.ini (settingStuff.ino:678-686) -> chip stack overflow/panic/reboot loop expected; 1.x has a guard 'if (!writeSettings(show)) return;'. Host test on real code blocks: dev and 57321a2a5 do not end, 1.x does; matches TASK-890. Evidence _evidence/readsettings-recursion-20270101/. Fix: the same guard as 1.x + host test red on the old code. Milestone 2.0.5; does not hold 2.0.4.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 readSettings() returns on a failed writeSettings() (same guard as 1.x); a host test is red on the old code and green on the fix.
- [ ] #2 When settings.ini cannot be made, the MQTT unique id is filled if it is empty, and an id already in RAM stays; a host test is red on the old code and green on the fix.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 16:14 claimed by Claude-dev (lane/task-4019, wt-claude-4019; then TASK-4022).

2027-01-01 16:20 code+host test written (wt-claude-4019, lane/task-4019, base 9f2cf2281; not tested/committed yet); approach agreed: guard as 1.x + fill unique ID; consequence documented: without FS starts on defaults (also no web password; same as 1.x, LAN trusted; not proven on unit); flush every 2 s when dirty already exists (outside task). Post-bench order Claude-dev: 4019 -> 4022 -> 3920 row; Claude-webui: 4008/4015; then landings.

2027-01-01 17:00 AC2 added (approved by coordinator 17:20). AC/test list: _evidence/task-4019/AC-TESTS.md; nothing run yet (after bench klaar). Claude-dev writes the notes/ticks in its lane; leave the task file alone until landing.
<!-- SECTION:NOTES:END -->
