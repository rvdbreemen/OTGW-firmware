---
id: TASK-3373
title: >-
  sat_boiler_emulator: a --fault option that sets bit 0 (fault) in the MsgID 0
  slave status, so the TASK-3328 fault stop can be benched
status: To Do
assignee: []
created_date: '2026-12-10T12:45:51Z'
updated_date: '2026-12-22T12:02:17Z'
labels:
  - sat
  - test-tooling
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1312000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench finding for TASK-3328 (the fault stop: CS=10 and CH=0 every tick while slave status bit 0 is set): scripts/sat_boiler_emulator.py always sends slave_status 0x00 (build_status_frame(slave_status) already has the parameter, scripts/sat_boiler_emulator.py:227; the CLI and dry-run use 0x00, around :315 and :345), so no fault can be offered on the bench. Scope: scripts only, no src, so no bump. Transport check, to be done as part of the task and stated plainly if none works: (1) the OT-Direct bridge on port 25238 cannot carry a boiler answer: a raw B-line sent as input is rejected by handleOTDirectCommand (module docstring of the emulator, 'INPUT VS OUTPUT ASYMMETRY'), and on a PIC unit it only relays commands to the PIC; (2) POST /api/v2/sat/force-boiler only asserts boiler-present for the availability gate, it sets no status byte; (3) candidate to check: the /otgw_simulation.log replay (OTGW-Core.ino:4677, :4814), whose frames carry bReplayed: the status byte is stored by publishSlaveStatusState (OTGW-Core.ino:2664), whether a replayed MsgID 0 line reaches it and sets OTcurrentSystemState.SlaveStatus is NOT verified yet. If no transport can carry the frame, the task says so and ends as a documented finding with the dry-run frame only.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 sat_boiler_emulator.py has a --fault option that sets bit 0 of the slave status in the MsgID 0 READ-ACK frame; without it the frame is unchanged (0x00)
- [ ] #2 A host test checks the frame: with --fault the data value low byte has bit 0 set and the parity bit is right, without it the frame equals the old output
- [ ] #3 The task states which transport can carry the fault frame to a unit (replay file, bridge, REST, other) with evidence from the firmware code or a bench run, or states that none can
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
