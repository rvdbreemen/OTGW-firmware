---
id: TASK-2943
title: >-
  Field check TASK-1803 AC2: SW=/SH= turn the thermostat's next READ 56/57 into
  one WRITE
status: In Review
assignee: []
created_date: '2026-11-20T01:28:00Z'
updated_date: '2026-12-07T04:24:57Z'
labels:
  - otdirect
  - field
milestone: 2.1.0
dependencies: []
ordinal: 1074000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-1803 AC2 (OT-Direct gateway mode, host-proven by tests/test_otd_relay_rw.py). Needs a thermostat in OT-Direct gateway mode. Waived for 2.0.0 by Robert, Discord DM 1573146152524587149 ('A', reply to the coordinator's question 1573145337458065529): close the 2.0.0 task with a field waiver and one 2.1.0 follow-up per field AC.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 SW= and SH= turn the thermostat's next READ 56/57 into one WRITE, as the PIC (including its MsgID 6 permission gate) (field capture)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: tests/test_otd_relay_rw.py exists; V: test file exists on origin/dev; task file titled Field-check, ACs unticked, waiver DM 1573146152524587149. Reason for In Review: Host-proven code merged; AC needs thermostat reading 56/57. Remaining: Field capture. Per Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom."

2026-12-07 otgw-docs (pointer, no status or AC change): bench note 2026-12-07 in TASK-1803: real-thermostat + PIC 6.8 case still not established.
<!-- SECTION:NOTES:END -->
