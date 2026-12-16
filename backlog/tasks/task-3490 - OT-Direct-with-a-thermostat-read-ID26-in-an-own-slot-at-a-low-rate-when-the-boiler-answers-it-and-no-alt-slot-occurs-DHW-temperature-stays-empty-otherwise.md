---
id: TASK-3490
title: >-
  OT-Direct with a thermostat: read ID26 in an own slot at a low rate when the
  boiler answers it and no alt slot occurs (DHW temperature stays empty
  otherwise)
status: To Do
assignee: []
created_date: '2026-12-16T23:15:29Z'
labels:
  - ot-direct
  - gap
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1397000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
OT-Direct gateway mode with a thermostat connected sends no frame of its own between the thermostat's (OTDirect.ino:2298, otdOwnFramesAllowed :1270-1272, read at origin/dev 702b09ad9). The schedule entry for MsgID 26 (DHW temperature, :201) therefore goes out only in an alternative slot, and a slot exists only when the thermostat asks a Data-ID that the boiler answered Unknown-DataID three times or UI= marked (otdIsAltSlot :2421-2426, otdAltSlotTaken :2462). A thermostat that never asks such an ID (a Nefit NXT HRC 24/CW4 on an OTGW32 in two captures of a tester: ID26 in any source 0, boiler Unknown-DataID only for ID9, which is never a slot) leaves the v2 DHW temperature empty (model.dhw is filled only from an ID26 ACK, v2.js:2767), although the equipment matrix shows that boiler answering ID26 in other users' logs. This follows the PIC (one own frame per thermostat frame, only in alternative slots); this task asks whether to deviate from that parity with one low-rate own read. The display side is the DHW box task (Robert chose B in 2.0.0); this task is the data side and is NOT for 2.0.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Step 1, facts first: read the PIC source (gateway.asm) for when the PIC sends its own request with a thermostat on the bus and whether it ever polls MsgID 26 there; the result and the decision to deviate from PIC parity (Robert's own words, quoted with the DM id or interactive stamp) are in the task notes before any code is written
- [ ] #2 Host test on the real scheduler code with a fake thermostat that never asks an alternative-slot Data-ID (only IDs the boiler answers): MsgID 26 is read in an own slot at most once a minute, the thermostat's frames are answered as before (no delayed or dropped thermostat reply), red on the current code and green on the fix
- [ ] #3 Host test: when an alternative slot occurs the existing slot path is unchanged and no extra frame is sent for MsgID 26 in addition; the read stops (entry disabled) after three Unknown-DataID answers and MsgID 0, 9 and 100 are never counted as unsupported
- [ ] #4 Bench .76 later (60 min cap, bench-tester): with a thermostat connected, MsgID 26 appears in the frame log at most once a minute, the thermostat traffic and SAT flow reads (MsgID 25, ADR-224 slot for MsgID 28) keep their rate, and the v2 DHW temperature fills when the boiler answers
- [ ] #5 python evaluate.py --quick shows no new FAIL and python scripts/run_tests.py is green for the OT-Direct tests
<!-- AC:END -->
