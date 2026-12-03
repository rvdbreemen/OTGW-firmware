---
id: TASK-3194
title: >-
  Origin flag at enqueue: bridge-origin commands not recorded in EV_PIC_CMD or
  the print (ADR-302 dec 8)
status: To Do
assignee: []
created_date: '2026-12-02T11:42:00Z'
labels:
  - telemetry
milestone: 2.0.0
dependencies: []
ordinal: 1214000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of the telemetry flip review (architect second read, 2026-12-02), ADR-302 decision 8 (bridge traffic is not recorded). The flip fixes the direct bridge debug lines and the OT-Direct ring (c201a5e87, dd78ec58b, daaaf3c0f). Open: commands that are queued by addCommandToQueue()/sendPICSerial() carry no origin, so a command whose source is the bridge cannot be told apart in OTGW-Core.ino 4093/4107/4351-4407 (cmdqueue[].cmd prints) and in EV_PIC_CMD (sendPICSerial, 4617-4619). Read in the lane: Classic port 25238 bytes go only to enqueuePICTx() and never reach these lines, so the exposure is limited to paths where a bridge-origin command is converted into a queued command (to be confirmed by the task). Also note: checkCommandResponse (OTGW-Core.ino 4306-4312) prints an unmuted raw PIC line that is not XX: ; this is PIC output, not bridge input, listed for the decision only. Decision needed from the architect whether ADR-302 dec 8 covers queued commands at all.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test with a bridge-origin command through the enqueue path is red on the old code and green on the fix: no EV_PIC_CMD event and no recorded debug line carry the command text
- [ ] #2 Architect confirms in the task notes whether ADR-302 decision 8 covers queued commands and the unmuted checkCommandResponse raw PIC line (OTGW-Core.ino 4306-4312)
- [ ] #3 Bench check by otgw-bench-tester on a Classic unit and an OT-Direct unit: a command sent over port 25238 does not appear in the remote telemetry stream; after the flip build only
<!-- AC:END -->
