---
id: TASK-3194
title: >-
  Origin flag at enqueue: bridge-origin commands not recorded in EV_PIC_CMD or
  the print (ADR-302 dec 8)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-02T11:42:00Z'
updated_date: '2026-12-03 21:54'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 22:5x otgw-poc-dev, read at origin/dev d489430fb (nothing run on a unit). FACT: (1) Classic: handlePICSerial() passes the bridge bytes to enqueuePICTx(sRaw, rawLen) only (OTGW-Core.ino ~6942); it calls neither addCommandToQueue() nor sendPICSerial(), so no EV_PIC_CMD and no queue print can carry bridge text. New guard tests/test_bridge_line_never_queued_3194.py (3 tests green; a mutant that queues sWrite fails 2 of them). (2) OT-Direct: the bridge line goes through sendPICSerial() but sets otdBridgeLine (EV_OTD_CMD skipped, debug line muted) and the ring entry carries it (test_otd_ring_bridge_flag_3135.py, TASK-3135). (3) remoteTelemetryEvBridge() writes nothing (RemoteTelemetryDevice.h ~829). So AC#1 has no red case: there is no leak of bridge TEXT to reproduce on the old code; the guard pins the closed state. REMAINING for the architect (AC#2): a) a bridge GW=/SB=/VR=/TS=/IT=/OH=/GA-GB=/LA-LF= makes triggerReadoutForSettingsCmd queue a derived PR=x (EV_PIC_CMD says only that a settings command happened, not its text or value); b) the PIC answer lines (checkCommandResponse raw line, OTGW-Core.ino ~4306) = response direction, same as TASK-3210 point 3; c) the Ser2net 'Removing [%s] from queue' line prints a queued non-bridge command. Decision wanted: does decision 8 cover a) and c)? No code change made. Not built.
<!-- SECTION:NOTES:END -->
