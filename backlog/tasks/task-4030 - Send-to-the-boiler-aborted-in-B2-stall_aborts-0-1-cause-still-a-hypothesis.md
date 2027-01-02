---
id: TASK-4030
title: >-
  Send to the boiler aborted in B2 (stall_aborts 0 -> 1), cause still a
  hypothesis
status: Done
assignee:
  - '@claude-dev-2'
created_date: '2027-01-01T12:37:00Z'
updated_date: '2027-01-02T13:12:09Z'
field_updated_at:
  status: '2027-01-02T13:12:09.989Z'
  content: '2027-01-02T13:12:09.990Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: medium
workflow_history:
  - at: '2027-01-01T23:24:56Z'
    from: To Do
    status: In Progress
  - at: '2027-01-02T13:12:09Z'
    from: In Progress
    status: Done
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 12:36 (TASK-3920 phase 1 B2 window): a send to the boiler was aborted (stall_aborts 0 -> 1). The guard is also in the normal firmware; cause still a hypothesis. See check-dev2-details/Claude-dev-2 for the detail. Milestone 2.1.0; owner Claude-dev-2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The cause of the aborted send to the boiler is found and fixed, or the task notes why the guard makes it harmless; a test is red on the old code.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Test that is red on the old library: a hold-up between the stamp and the real start of the frame. 2. Set the stamp after rmt_transmit() has started the frame; the limit stays 50 ms. 3. Library commit on a branch of the fork, pushed first. 4. Library pointer with the test and a version bump in one commit. 5. Build, and a run on a unit together with TASK-4029.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 12:43 Claude-dev-2 facts: stall_aborts 0 -> 1 in window B2 of TASK-3920 run1 and stays 1; 1 of 5019 sent frames. Code: OpenTherm::process() in src/libraries/OpenTherm/src/OpenTherm.cpp aborts a send when the start stamp is older than 50 ms (TX_STALL_RMT_TIMEOUT_US); a frame lasts 34 ms; sendFrameRmt() sets the stamp before rmt_transmit(); if the loop stalls >16 ms in between a healthy frame can be cut off. Also present in normal firmware. Hypothesis, not measured on the wire; effect on the boiler unknown. Details _evidence/task-3920/check-dev2/README.md points A and D.

2027-01-01 18:10 OMP-Coordinator GO for TASK-4030 before a new TASK-4029 run; diagnosis: stall_aborts also exists in old code; short bench measurement (30 min, O/N, no build) planned.

2027-01-02, Claude-dev-2. Cause found in the code and shown on the host. sendFrameRmt() set the start stamp before rmt_transmit(), and that call starts the hardware only at its end. Held up in between for more than 16 ms (a flash erase stops both cores, or a task with a higher priority runs), the frame on the wire is healthy and process() cuts it off at 50 ms after the stamp. Shown with the real OpenTherm.cpp and a stub of the RMT peripheral: from 17 ms on the frame is cut, on the boiler side and on the thermostat side; 0, 10 and 15 ms pass.

Repair: library commit e6317322e sets the stamp after rmt_transmit() has started the frame, and only when the frame still runs. It is on branch stall-from-start-4030 of the fork, on top of 1f283fa, pushed by OMP-Docs. The pointer moves in the commit that carries this note. The yes of Robert for it was relayed by OMP-Coordinator (DM 1588664311214121033); I did not see it myself.

Evidence on this lane: tests/test_ot_rmt_stall_limit_4030.py 6 tests OK with e6317322e; with the library of origin/dev (OTGW_SRC_REV) 24 cases fail by assertion. One of the six, a hold-up while the frame plays, also passes on the old library: it guards, it does not prove the repair. test/host/opentherm_rmt: 73 passed, 0 failed. More in OTGW-field-data/_evidence/task-4030/README.md. Claude-architect read the library commit: no blockers.

Not proven: that this was the cause of the one aborted frame in window B2 of TASK-3920 (1 of 5019). It fits: that window had flash erases all the time. Not built and not run on a unit yet.

Side effect for the hold trace (bench builds only): the start stamp now lies just after the real start instead of just before it. A hold-up at that point makes a frame look later than it was. So counts of late frames from before and after this commit cannot simply be compared: use the same library on both sides of a comparison.

2027-01-01 21:58 architect review OK (no blockers); hold-trace measurement point shifts -> 4029 comparison uses the same library on both sides; landing after tests/build/bench and after the 2.1.0-beta publication.

2027-01-02 14:10, Claude-dev-2, proof on a unit. Speed run of TASK-4029 on unit 2 (.48, OTGW32), by OMP-bench-tester, 13:15 to 14:07: 30 minutes of heavy uploads in five windows, 1661 messages to the boiler, stall_aborts 0 in every window. On 1 January this unit cut off 5 messages in 40 minutes of the same load. With that number still true, 30 minutes without one happens about 1 in 40 times by chance, so this is good evidence and no proof. No boiler was connected.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A healthy message to the boiler is no longer cut off when the main loop is held up while the message starts. The library set the start time before the hardware had started; now it sets it after the start (library commit e6317322e, on dev in 83dddd116). The limit stays 50 ms.

AC1: cause found in the code and shown with the real OpenTherm.cpp on the host: a hold-up of 17 ms or more cut off a healthy message. tests/test_ot_rmt_stall_limit_4030.py: 6 tests OK with the repair, 24 cases fail with the library from before it. On a unit: 0 of 1661 messages cut off in 30 minutes of heavy uploads, on 1 January 5 in 40 minutes (ledger of 2.1.0-beta.7+1fb0be7; OTGW-field-data/_evidence/task-4029/speed2/REPORT.md).

Not verified: that this was the cause of the one aborted message in window B2 of TASK-3920; it fits, but nobody recorded it on the wire. The 0 on the unit can be chance, about 1 in 40. The run for criterion 1 of TASK-4029 counts stall_aborts again.
<!-- SECTION:FINAL_SUMMARY:END -->
