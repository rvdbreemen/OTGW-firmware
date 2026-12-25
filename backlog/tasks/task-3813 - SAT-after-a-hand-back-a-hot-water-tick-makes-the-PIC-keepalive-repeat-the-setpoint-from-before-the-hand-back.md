---
id: TASK-3813
title: >-
  SAT: after a hand-back a hot-water tick makes the PIC keepalive repeat the
  setpoint from before the hand-back
status: In Review
assignee:
  - '@lane-1x'
created_date: '2026-12-24T08:18:40Z'
updated_date: '2026-12-25T10:32:42Z'
field_updated_at:
  status: '2026-12-25T10:32:42.699Z'
  assignee: '2026-12-24T18:37:26.640Z'
  content: '2026-12-25T10:32:42.699Z'
labels:
  - sat
  - bug
milestone: 2.0.0
dependencies:
  - TASK-3807
priority: medium
ordinal: 3769000
workflow_history:
  - at: '2026-12-24T08:18:41Z'
    status: To Do
  - at: '2026-12-24T18:37:26Z'
    from: To Do
    status: In Progress
  - at: '2026-12-24T19:30:35Z'
    checked: {ac: [1, 2, 3, 4, 5]}
  - at: '2026-12-25T10:32:42Z'
    from: In Progress
    status: In Review
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
PIC boards only. SAT is heating (CS=62 in the simulation), the flow or outside temperature goes missing and SAT hands the boiler back (CS=0, CH=1, MM=T). When the boiler then reports a fault while hot water runs, the hot-water tick sends MM=, and 80 ms later the keepalive sends the old CS=62.0. It repeats that about every 31 s until the fault ends. With a fault and no hot water it goes well (CS=10, CH=0).
Cause, src/OTGW-firmware/SATcontrol.ino at 55ce1c423: satResetCmdCache() (from :672) clears bLastSentValid but keeps fLastSentCS. satSendMM() sets the shared bLastSentValid again (:803). satPicCSKeepalive() (:757) then sees a valid cache and sends fLastSentCS.
It conflicts with ADR-344, Verification point 6: from the pass that clears the hand-back flag to the first fault-stop send, SAT sends no CS other than 10.
From reading only, not simulated: the same can happen without a fault, when the missing temperature comes back during a draw.
Evidence: OTGW-field-data/_evidence/task-3807/probe_old_cs_after_handback.py and .log. A simulation of the real control loop, not a real boiler or PIC. The defect is on the old code and with the change of TASK-3807 alike.

Direction of otgw-architect, not tried: forget the old CS at the hand-back in satDisable(), not in satResetCmdCache(), because that also runs after a PIC restart.

Robert, interactive in the coordinator session, answer received about 09:07 on 2026-12-24: "Ja, 2.0.0, voor RC3 (Recommended)". Own commit, after TASK-3807.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 First step: a host test on the real control loop is red on the old code, for a missing flow temperature and a missing outside temperature, each with fault and hot water after a hand-back from heating.
- [x] #2 The case without a fault, the temperature comes back during a draw, is tested. If it cannot happen, the notes say why, with file:line.
- [x] #3 After the fix SAT sends no CS from before the hand-back in these cases.
- [x] #4 A draw without a hand-back keeps its CS keepalive (entry 232), also after a PIC restart.
- [x] #5 The fix is checked against the recorded SAT decisions; the notes name the entries by number, at least 220, 221, 232, 643 and 656.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24 16:29: the coordinator gave this task to lane-1x (it was with the SAT session, which waits on an open dialog).

Change: satDisable() in SATcontrol.ino sets state.sat.fLastSentCS to 0, so the keepalive has no old CS= to repeat after a hand-back. It is not in satResetCmdCache(), because that also runs after a PIC restart, where the keepalive of a draw must go on (AC4).

AC5, compared with the register: entries 220 (maximum modulation during a draw), 221 (no resend during a draw), 232 (the CS= keepalive goes on during a draw), 643 (a draw goes before the fault stop) and 656 (the fault stop after a hand-back). No conflict found: only the CS= from before a hand-back is forgotten; a draw without a hand-back keeps its keepalive.

lane-1x, 2026-12-24 20:30: tested on the host, not on a unit, and not built for a unit. AC1 to AC4: tests/test_sat_old_cs_after_handback_3813.py, 6 tests green. Its class OldCodeGoesRed compiles the same source without this change and there the old CS= is on the wire again, with fault and hot water and with the value coming back during a draw. The keepalive of a draw without a hand-back goes on, also after a PIC restart. The list of 78 SAT test files is green on this change together with TASK-3807.

One of those files, tests/test_sat_loop_integration.py, was red in the first run and green on the repeat with the same firmware code: a compile stopped without an error line, no check on a SAT value failed. Memory pressure is likely, not proven. Logs: OTGW-field-data/_evidence/task-3813-3807_2026-12-24/.

2026-12-25: public in 2.0.0-beta.883 (release commit 8b68c09f1, published 11:25). Change: d317bf5b5, made as 2.0.0-beta.858.

2026-12-25 11:32, coordinator: to In Review. Every criterion is ticked; the task waits for a field signal of 2.0.0-beta.883.
<!-- SECTION:NOTES:END -->
