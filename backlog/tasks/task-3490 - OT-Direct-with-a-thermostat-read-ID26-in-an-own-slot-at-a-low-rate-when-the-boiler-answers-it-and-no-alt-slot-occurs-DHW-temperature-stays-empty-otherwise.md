---
id: TASK-3490
title: >-
  OT-Direct with a thermostat: read ID26 in an own slot at a low rate when the
  boiler answers it and no alt slot occurs (DHW temperature stays empty
  otherwise)
status: To Do
assignee: []
created_date: '2026-12-16T23:15:29Z'
updated_date: '2026-12-16T23:22:27Z'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-17 otgw-architect, open point (read at origin/dev 702b09ad9, no capture read by me): the capture facts relayed by BlueFlame list gateway R frames ID0 x22 and ID1 write x32 as own frames. That is NOT confirmed: if the R letter marks every request sent to the boiler, they can be the thermostat's relayed frames with an override applied (the CS override in the ID1 write, the CH-enable rewrite in ID0, ADR-208 and ADR-229). If they were own scheduler frames, the thermostat flag was false at that time and the 10 s tier would have sent ID26 as well (the entry was not disabled: the boiler never answered it Unknown-DataID). A T-versus-R comparison per frame in otframes.log (a thermostat T ID1 write with another value just before each R ID1) settles it, and it decides whether the premise of this task (no own slot ever) holds for that unit. Confirmed by code: the ID28 own reads are the ADR-224 slot (OTDirect.ino:2584-2606, every 30 s while SAT needs the return), the ID9 READ-ACK is the reply rewrite of otdRemoteOverrideReply (:1892-1913, call :1933), ID9 and ID100 are never alternative slots (:527-529).

2026-12-17 BlueFlame's frame pairing of capture 225416 (message of 2026-12-17 relayed by the coordinator; stdlib python over otframes.log, nearest preceding T within 4 frames, always exactly 1 frame before R, order T R B A; not re-run by the architect) settles the open point above: R ID1 write x32 all paired, 0 equal to the thermostat's value (T always 4B00 = 75.0; R 0A00 = 10.0 x23, 2B00 = 43.0 x9), boiler ack equals R 32/32, answer A to the thermostat equals the thermostat's own value 32/32. R ID0 status x22 all paired, all the same change: master status high byte 03 (CH enable + DHW enable) becomes 02 (CH enable cleared), boiler ack equals R, A equals T. Timing: R ID0 CH-enable cleared 22:54:49 to 22:57:00; R ID1 = 10.0 from 22:54:48 to 22:56:59, 43.0 from 22:57:05 to 22:57:57, none after 22:57:57; flame on 22:57:39 during the 43.0 phase; afterwards the thermostat's 75.0 reaches the boiler unmodified. So the R ID0 and ID1 frames are the thermostat's frames with an override applied, NOT own scheduler frames, and no R frame shows an alternative slot: the premise of this task holds for that unit. NOT established: what produced the override (SAT, a setting, gateway logic); the capture facts do not say. AC1 stays as written.
<!-- SECTION:NOTES:END -->
