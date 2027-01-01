---
id: TASK-4019
title: >-
  readSettings() recurses forever when LittleFS does not mount or has no
  settings.ini
status: To Do
assignee:
  - '@claude-dev'
created_date: '2027-01-01 01:21'
updated_date: '2027-01-01T16:12:00Z'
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
<!-- AC:END -->
