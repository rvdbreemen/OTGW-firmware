---
id: TASK-3187
title: 'Telemetry flip review M6: Start() drops capture from before the consent'
status: To Do
assignee: []
created_date: '2026-12-02T08:11:00Z'
labels:
  - remote-telemetry
milestone: 2.0.0
dependencies: []
ordinal: 1215000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Flip review M6. Fixed in 01afa6536. tests/test_remote_telemetry_start_drops.py (wiring, red on old Start).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Start and Stop share remoteTelemetryDropCaptured(); wiring test red on old Start
<!-- AC:END -->
