---
id: TASK-3188
title: >-
  Telemetry flip review M7: settings snapshot never records the tail of a long
  line as a key
status: To Do
assignee: []
created_date: '2026-12-02T08:14:00Z'
labels:
  - remote-telemetry
milestone: 2.0.0
dependencies: []
ordinal: 1216000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Flip review M7. Fixed in 01afa6536. tests/test_remote_telemetry_races.py.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Real snapshotReadLine/ParseLine on the host: a long line gives (cut), the next line survives; mutant red
<!-- AC:END -->
