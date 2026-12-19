---
id: TASK-3601
title: >-
  SAT on PIC boards: detect and report when the control setpoint does not reach
  the boiler (no MsgID 1 on the bus)
status: To Do
assignee: []
created_date: '2026-12-19T21:16:48Z'
labels:
  - sat pic diagnostics
dependencies:
  - TASK-3600
priority: high
ordinal: 3598000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On a PIC board SAT cannot tell whether its CS= reaches the boiler: the PIC acknowledges CS= on the serial link (CS: 80.00) also when the thermostat sends no MsgID 1 and nothing is substituted (TASK-3600). Detect it from the bus: stamp the time of every R or B MsgID 1 frame in processOT (OTGW-Core.ino near the ADR-118 override capture, :3043-3058); while SAT is active with CH=1 and a CS of 8 C or more, no such frame for 120 s raises a warning state. Same check for MsgID 14 (MM=). PIC boards only.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test cut from the real source shows the warning set after 120 s without an R or B MsgID 1 frame while SAT holds CH=1 and CS>=8, and cleared by the next such frame
- [ ] #2 The same test shows no warning on OT-Direct, with SAT off, with CH=0, or with CS below 8
- [ ] #3 The warning is visible in the SAT status (REST /api/v2/sat and MQTT), in the web UI SAT panel, and as one telnet line per change
- [ ] #4 A counter of seconds without delivery is in the SAT tick or the health record, so remote telemetry shows it
- [ ] #5 Replay of a capture in which the thermostat stops sending MsgID 1 sets the warning; a capture with regular MsgID 1 does not
<!-- AC:END -->
