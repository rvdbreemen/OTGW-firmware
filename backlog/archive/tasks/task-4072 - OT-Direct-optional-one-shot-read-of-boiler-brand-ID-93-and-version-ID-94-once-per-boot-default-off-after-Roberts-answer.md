---
id: TASK-4072
title: >-
  OT-Direct optional one-shot read of boiler brand ID 93 and version ID 94 once
  per boot (default off, after Robert's answer)
status: To Do
assignee: []
created_date: '2027-01-02T15:12:26Z'
updated_date: '2027-01-02T19:07:47Z'
field_updated_at:
  content: '2027-01-02T19:07:47.349Z'
labels:
  - firmware
  - otgw32
  - needs-maintainer-ok
milestone: 2.2.0
dependencies: []
priority: low
type: feature
ordinal: 3918000
workflow_history:
  - at: '2027-01-02T15:13:21Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Split out of TASK-4071 on coordinator order (2027-01-02): the optional active read of the boiler brand name (ID 93) and brand version (ID 94). ADR-440 keeps it as an open question: default PASSIVE brand text from thermostat frames costs zero bus traffic; this task exists only after Robert's answer on whether the gateway may ask 93 and 94 once after start. Rules fixed in ADR-440 Decision Contract: setting default off; only 93 and 94, never 95; once per boot and only when the thermostat did not ask them in this boot; OT-Direct master mode and gateway free slots only (the otdAltSlotTaken rule of TASK-1707; with a thermostat that asks only known IDs it never gets a turn, documented); request index 0, then up to the length (cap 49), one frame per free scheduler turn below MsgID 0, 25 and SAT priority, never in monitor mode; stops on UNKNOWN-DATAID, DATA-INVALID or timeout; no periodic repeat. The passive build of TASK-4071 pairs own requests (R-frames) with the answers, so the one-shot text builds through the same path. PIC (Classic) active read is out of scope: PIC firmware 6.6/6.8 support StringCharacter for 93/94/95, 5.8 does not, and the PM= chain (pmChainTick/s_prioSlotAnswered) ends at the first answer.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Robert's answer on the open question of ADR-440 is recorded (adr answer / register) and the task scope and milestone are set accordingly; nothing is built before that answer
- [ ] #2 Setting exists, default off; when on: one-shot read of ID 93 and 94 only, never 95, once per boot, only when the thermostat did not ask them in that boot; master mode and gateway free slots only (otdAltSlotTaken rule), documented in the manual
- [ ] #3 One-shot state machine: request index 0, then up to the length (cap 49), one frame per free scheduler turn below MsgID 0, 25 and SAT priority, never in monitor mode; stops on UNKNOWN-DATAID, DATA-INVALID or timeout; no periodic repeat; the brand/version text builds through the passive pairing path (own R-frame counts as the paired request)
- [ ] #4 Host tests red on probing 95, repeating, running in monitor mode or running without the thermostat-ask check; green on the normal one-shot walk and on stopping at a refusal or timeout
- [ ] #5 Field or bench evidence with a tester boiler that supports 93: no refusals or bus-load complaints; ADR-440 moves from Proposed to Accepted only by Robert
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 (Robert DM 1588960385300561994, 17:41 local, entry 743): 93/94 must be read at least once and within 30 minutes after every reboot; the optional one-shot is now mandatory and folded into TASK-4071 (boot read AC6: never 95, free turns only, index 0..HB inclusive, retries until complete or refused). This task is superseded by TASK-4071 and can be closed.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Dropped, not Done: nothing was built under this task. Robert decided (DM 1588960385300561994, 2027-01-02) that the texts of IDs 93 and 94 are read after every reboot, so the optional setting of this task is no longer wanted. The reading is in TASK-4071. Closed by OMP-Coordinator, 2027-01-02 19:58. The criteria are open and lapse with the task.
<!-- SECTION:FINAL_SUMMARY:END -->
