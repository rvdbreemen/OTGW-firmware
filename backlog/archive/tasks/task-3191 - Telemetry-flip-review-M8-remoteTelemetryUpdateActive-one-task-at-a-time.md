---
id: TASK-3191
title: 'Telemetry flip review M8: remoteTelemetryUpdateActive one task at a time'
status: To Do
assignee: []
created_date: '2026-12-02T08:22:00Z'
labels:
  - remote-telemetry
milestone: 2.0.0
dependencies: []
ordinal: 1219000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Flip review M8. Fixed in 01afa6536. tests/test_remote_telemetry_races.py.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 8 threads never inside the Claim together; always-grant mutant red
<!-- AC:END -->
