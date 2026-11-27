---
id: TASK-3027
title: >-
  Web UI: the disabled remote-telemetry switch on a no-PSRAM board shows checked
  and cannot be switched off
status: To Do
assignee: []
created_date: '2026-11-22T02:21:00Z'
labels:
  - remote-telemetry
  - webui
dependencies: []
priority: low
ordinal: 1128000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench .61 (no PSRAM), 2.0.0-beta.425+bbb803c, 2026-11-22 (otgw-bench-tester, OTGW-field-data/bench-otgw32/2026-11-22_telemetry-part1-bbb803c/tel1-ui3-61): when remotetelemetry is true (set through REST), Settings > General shows the switch disabled AND checked; the user cannot turn it off in the UI. The firmware keeps it off (no PSRAM), so nothing is sent, but the stored setting stays true.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 On a board without PSRAM a stored remotetelemetry=true can be switched off in the UI (or is shown unchecked and stored false), checked in the browser on .61
<!-- AC:END -->
