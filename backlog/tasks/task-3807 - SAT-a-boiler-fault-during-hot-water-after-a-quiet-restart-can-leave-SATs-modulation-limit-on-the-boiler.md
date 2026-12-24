---
id: TASK-3807
title: >-
  SAT: a boiler fault during hot water after a quiet restart can leave SAT's
  modulation limit on the boiler
status: In Progress
assignee:
  - '@lane-1x'
created_date: '2026-12-24T08:18:27Z'
updated_date: '2026-12-24T18:37:32Z'
field_updated_at:
  status: '2026-12-24T18:37:32.243Z'
  assignee: '2026-12-24T18:37:32.243Z'
  content: '2026-12-24T18:37:32.243Z'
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
- [ ] #1 First step, before any fix: a host test on the real control loop is red on the old code: quiet restart, outside temperature missing, fault bit and hot-water bit together for at least one control tick, both gone before the next one. Expected after the fault: exactly one CS=0, CH=1 and MM=T.
- [ ] #2 The same test with a missing flow temperature instead of the outside temperature. If this path cannot happen, the notes say why, with file:line.
- [ ] #3 Both tests are green on the fix, and the existing quiet restart tests stay green: without a fault there is still one hand-back at boot.
- [ ] #4 The fix is checked against the recorded SAT decisions; the notes name the entries by number.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24 16:29: the coordinator gave this task to lane-1x (it was with the SAT session, which waits on an open dialog).
<!-- SECTION:NOTES:END -->
