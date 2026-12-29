---
id: TASK-1973
title: >-
  OT-Direct/PIC: readable text for manufacturer OEM fault codes and TSP/FHB
  entries (per-brand tables)
status: To Do
assignee: []
created_date: '2026-11-15T13:12:00Z'
updated_date: '2026-12-29T19:44:17Z'
field_updated_at:
  labels: '2026-12-29T19:34:47.588Z'
  content: '2026-12-29T19:44:17.512Z'
labels:
  - github
  - needs-maintainer-ok
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1007000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Remainder of TASK-1642 / GitHub #10 (STemplar). The generic part is on the 2.x line: ASF flags as six bit topics, RBP flags as four bit topics, OEMFaultCode as a number (OTGW-Core.ino:3202-3218, :2810-2819). Readable text for the OEM fault/diagnostic codes (MsgID 5 LB, MsgID 115) and the TSP/FHB entries (MsgID 10-13) is manufacturer-specific: the OpenTherm spec defines only the numbers. Needs a design first (feature design in #dev-sat-mqtt): which brands, the cited source per brand table, where the text appears (MQTT topic, web UI, HA attribute), and flash cost (the app slot is at 94 %, TASK-1955).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Design agreed in #dev-sat-mqtt: brands, source per table, where the text appears, flash budget
- [ ] #2 First brand table implemented with its source cited and a host test on the real lookup
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Step 1 (2.1.0): publish the raw OEM fault and TSP values (MsgIDs 5, 11, 13, 72, 73, 89, 91, 115) on MQTT, REST and the web UI, without any text per brand. Step 2: a user-fillable lookup file per brand that turns a raw code into text; it needs a Remeha capture first (BlueFlame asks the reporter). Design points stay as in AC1 (brands, source per table, where the text appears, flash budget).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-29 decision (Robert, interactive question in the CLI session at 09:27, relayed by the coordinator at 09:30): GitHub issue #10 is planned for 2.1.0, raw OEM and TSP values first, then a user-fillable lookup file per brand. Source: https://github.com/rvdbreemen/OTGW-firmware/issues/10. Milestone is 2.1.0 (already set); the label needs-maintainer-ok is not on this task (labels: github). Plan: step 1 raw OEM fault and TSP values (IDs 5, 11, 13, 72, 73, 89, 91, 115) on MQTT, REST and UI; step 2 lookup file per brand, which needs a Remeha capture first. Not started.

2026-12-29 2.0.1 triage (Robert's order: pull all issues into 2.0.1): GitHub issue #10 (https://github.com/rvdbreemen/OTGW-firmware/issues/10, human readable ASF, RBP flags, TSP, FHB and OEM fault/service codes by STemplar). The generic part is Done in TASK-1642 (ASF/RBP bit topics and OEMFaultCode on the 2.x line in 2.0.0); this task is the per-brand readable-text remainder, moved from milestone 2.1.0 to 2.0.1. Label needs-maintainer-ok stays (Robert's go on the first brand table and its source).

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
