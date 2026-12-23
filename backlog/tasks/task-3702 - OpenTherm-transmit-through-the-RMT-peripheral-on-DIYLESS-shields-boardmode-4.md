---
id: TASK-3702
title: OpenTherm transmit through the RMT peripheral on DIYLESS shields (boardmode 4)
status: To Do
assignee: []
created_date: '2026-12-22T08:54:50Z'
updated_date: '2026-12-23T10:48:56Z'
labels: []
milestone: 2.1.0
dependencies: []
references:
  - https://github.com/rvdbreemen/OTGW-firmware/issues/738
priority: medium
ordinal: 3678000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 2026-12-22 (question 2 of the open answers, relayed by the coordinator): option "A. Vervalt, RMT-taak erbij (Recommended)". The RMT transmitter is used only on the OTGW32: BOARD_CAP_OT_TX_RMT is set on that profile alone (src/libraries/Platform/src/boards.h:366 at 35c76280a, checked in OTDirect.ino:472). The DIYLESS profile (boards.h:385-390) sends through the GPTimer. It is the same chip and the same combo image, so the code is already in it. Reading found no technical obstacle, but nobody has measured RMT on a DIYLESS shield.

Start only after the cause of GitHub #738 is known (TASK-3650), so that two changes do not mix. We have no DIYLESS board: the proof on hardware comes from a tester with a public beta.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The DIYLESS profile sends through RMT; a failed RMT channel falls back to the GPTimer, shown by a host test
- [ ] #2 tests/test_board_cap_ot_tx_rmt.py expects RMT on the otgw32 and diyless-s3mini profiles and on no other; red on the old code
- [ ] #3 A named public beta carries the change, and a tester with a DIYLESS shield reports valid boiler answers with tx.master.rmt true; the report is quoted here
- [ ] #4 Not started before the cause of GitHub #738 is recorded in TASK-3650
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, 2026-12-22 (interactive, in the answers of 10:06 and 10:11, relayed by the coordinator): milestone "2.0.0". The option he chose said that the 2.0.0 stable then waits for the cause of GitHub #738 and for the proof of a tester.

2026-12-23 otgw-docs: milestone 2.1.0, Robert, interactive 11:44: "Naar 2.1.0 (Recommended)". It replaces his choice of 2026-12-22 for "2.0.0" (note above).
<!-- SECTION:NOTES:END -->
