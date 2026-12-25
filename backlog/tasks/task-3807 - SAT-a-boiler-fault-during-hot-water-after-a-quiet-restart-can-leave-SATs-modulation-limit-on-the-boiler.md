---
id: TASK-3807
title: >-
  SAT: a boiler fault during hot water after a quiet restart can leave SAT's
  modulation limit on the boiler
status: In Review
assignee:
  - '@lane-1x'
created_date: '2026-12-24T08:18:27Z'
updated_date: '2026-12-25T10:32:41Z'
field_updated_at:
  status: '2026-12-25T10:32:41.259Z'
  assignee: '2026-12-24T18:37:32.243Z'
  content: '2026-12-25T10:32:41.259Z'
labels:
  - sat
  - bug
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 3763000
workflow_history:
  - at: '2026-12-24T08:18:28Z'
    status: To Do
  - at: '2026-12-24T18:37:32Z'
    from: To Do
    status: In Progress
  - at: '2026-12-24T19:31:17Z'
    checked: {ac: [1, 2, 3, 4]}
  - at: '2026-12-25T10:32:41Z'
    from: In Progress
    status: In Review
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
After a restart without a valid saved state, SAT hands the boiler back at boot and remembers this in _sat_quietHandedBack. When the outside temperature is missing and the boiler then reports a fault while hot water runs, one control tick can send MM= (maximum modulation) and return before the fault stop clears that flag. If the fault goes away before the next control tick, SAT believes that the boiler is still handed back and skips satDisable(). So CS=0, CH=1 and MM=T are not sent and the MM limit stays in force. It only limits the boiler when the maximum modulation setting is below 100.
Found by code reading, not reproduced. Source: OTGW-field-data/_comms/low_finding_mm_after_fault_2026-12-22.md. Line numbers in src/OTGW-firmware/SATcontrol.ino at origin/dev 98274a528: flag set :4803, checks :4829 and :4874, SAT active :9029, MM during hot water :9080, flag cleared by the fault stop :9148.

Suggested fix, not tried: clear _sat_quietHandedBack where the control tick sets state.sat.bActive = true.

Before RC3, not a blocker for RC2. Robert, interactive, 15:25 on 2026-12-23: "Ja, voor RC3 (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 First step, before any fix: a host test on the real control loop is red on the old code: quiet restart, outside temperature missing, fault bit and hot-water bit together for at least one control tick, both gone before the next one. Expected after the fault: exactly one CS=0, CH=1 and MM=T.
- [x] #2 The same test with a missing flow temperature instead of the outside temperature. If this path cannot happen, the notes say why, with file:line.
- [x] #3 Both tests are green on the fix, and the existing quiet restart tests stay green: without a fault there is still one hand-back at boot.
- [x] #4 The fix is checked against the recorded SAT decisions; the notes name the entries by number.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24 16:29: the coordinator gave this task to lane-1x (it was with the SAT session, which waits on an open dialog).

Change: the hot-water branch of the control tick in SATcontrol.ino clears _sat_quietHandedBack after it sent MM=, only with an OpenTherm command interface. SAT then sends the next hand-back. The suggested place, where state.sat.bActive becomes true, was not used: this line sits next to the command that makes the hand-back necessary.

AC4, compared with the register: entries 220 (maximum modulation during a draw), 221 (no resend during a draw), 643 (a draw goes before the fault stop) and 656 (hand back again after the fault when a temperature is still missing). No conflict found.

lane-1x, 2026-12-24 20:30: tested on the host, not on a unit, and not built for a unit. AC1 to AC3: tests/test_sat_dhw_fault_quiet_handback_3807.py, 15 tests green, for a missing outside temperature and a missing flow temperature; its class OldCodeGoesRed shows the old behaviour on the source without this change; without a fault there is still one hand-back at boot. The list of 78 SAT test files is green, the quiet restart tests among them. tests/test_sat_cold_cut_min_burn.py did not compile with this change, because its stubs did not know _sat_quietHandedBack; the stub was added and its tests on broken variants still find the faults.

2026-12-25: public in 2.0.0-beta.883 (release commit 8b68c09f1, published 11:25). Change: 0355a2552, made as 2.0.0-beta.859.

2026-12-25 11:32, coordinator: to In Review. Every criterion is ticked; the task waits for a field signal of 2.0.0-beta.883.
<!-- SECTION:NOTES:END -->
