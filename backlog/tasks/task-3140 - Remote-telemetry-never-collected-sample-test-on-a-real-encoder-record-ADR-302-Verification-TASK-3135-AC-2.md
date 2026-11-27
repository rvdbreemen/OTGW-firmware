---
id: TASK-3140
title: >-
  Remote telemetry: never-collected sample test on a real encoder record
  (ADR-302 Verification, TASK-3135 AC 2)
status: To Do
assignee: []
created_date: '2026-11-27T20:10:00Z'
labels:
  - bug
  - telemetry
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1190000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Required by ADR-302 Verification bullet 1 and by TASK-3135 AC 2: one host test builds a record with the real rtel::Recorder from a sample that carries every never-collected item (MAC bare hex and with ':', IPv4, SSID, host name, MQTT user, e-mail pattern, a unique_id topic, lat/lon) after the same redaction functions the firmware calls, and finds zero hits; a mutant that leaks one of them turns it red. Without it the privacy AC of TASK-3135 cannot close and the beta ships with 3135 open (otgw-architect). Follow-up of F5 in _comms/review_telemetry_field_list_1c19796a0_2026-11-27.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The sample test exists and finds zero hits for every item of the never-collected list on a record encoded by the real codec
- [ ] #2 A mutant that leaks one item (address, MAC, SSID, host name, e-mail, location) makes it red
<!-- AC:END -->
