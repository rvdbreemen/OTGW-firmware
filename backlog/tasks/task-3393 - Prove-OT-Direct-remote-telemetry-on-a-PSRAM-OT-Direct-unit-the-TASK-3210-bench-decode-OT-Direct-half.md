---
id: TASK-3393
title: >-
  Prove OT-Direct remote telemetry on a PSRAM OT-Direct unit (the TASK-3210
  bench decode, OT-Direct half)
status: To Do
assignee: []
created_date: '2026-12-10T22:10:50Z'
labels:
  - needs-hardware
  - telemetry
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1325000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3210 (keep the bridge command text out of the recorder on OT-Direct; ADR-312 second residual). Robert, interactive 23:06 (relayed by the coordinator), answered 'Waiver, Known issue' for the AC that needs a PSRAM OT-Direct unit: the OT-Direct half of the bench decode (TASK-3210 AC4) is not proven on hardware at the 2.0.0 stable. No PSRAM OT-Direct unit exists on the bench today, so this task waits for one. When the unit exists: the bench-tester runs the TASK-3210 AC4 decode on it (a port 25238 command typed while a REST command is sent, recording downloaded and decoded) and records the result so ADR-312's second residual can be updated to what the decode showed.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A PSRAM OT-Direct unit is available on the bench (owner and unit named in the task notes)
- [ ] #2 On that unit with the telemetry stream on, a port 25238 command (for example PR=A) is typed while a REST command is sent; the downloaded and decoded recording has no 'OTDirect bridge: Sending', '> ', 'OTD: cmd', 'Net2Ser' or ring-full line with the bridge command text and no EV_PIC_CMD or EV_OTD_CMD for it, and the REST command is still recorded; evidence path and ledger line quoted
- [ ] #3 ADR-312's second residual is updated to what the decode showed (through adr-kit; it stays Proposed until Robert accepts)
<!-- AC:END -->
