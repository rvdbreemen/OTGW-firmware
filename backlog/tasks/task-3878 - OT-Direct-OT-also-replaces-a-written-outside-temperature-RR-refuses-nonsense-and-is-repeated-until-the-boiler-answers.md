---
id: TASK-3878
title: >-
  OT-Direct: OT= also replaces a written outside temperature; RR= refuses
  nonsense and is repeated until the boiler answers
status: In Progress
assignee: []
created_date: '2026-12-25T23:01:35Z'
updated_date: '2026-12-26T15:12:35Z'
field_updated_at:
  content: '2026-12-26T14:21:14.740Z'
  status: '2026-12-26T15:12:35.958Z'
labels:
  - opentherm
  - otdirect
  - bug
milestone: 2.0.0
dependencies: []
references:
  - OTGW-field-data/_comms/audit_opentherm_2026-12-25.md
  - OTGW-field-data/_comms/opentherm-rc3-indeling_2026-12-25.md
priority: high
ordinal: 3834000
workflow_history:
  - at: '2026-12-25T23:01:39Z'
    status: To Do
  - at: '2026-12-26T15:12:35Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
With `OT=8.5` in force the gateway replaces the outside temperature (MsgID 27) only when the thermostat reads it. When the thermostat writes it, its own value goes to the boiler. The PIC replaces both (UserOutsideTemp, gateway.asm 6.6 :3057-3066).
`RR=` reads its number with atoi(): `RR=257` sends code 1 (boiler lock-out reset), `RR=abc` sends 0 and `RR=-1` sends 255. The PIC refuses these (RemoteRequest :5245, 0 to 255).
It also sends its request once. When the frame or the answer is lost, nothing happens and nobody is told. The PIC repeats until there is an answer (MessageID4 :2858-2864).

Robert, interactive in the coordinator session, 2026-12-25 23:48, on the question which findings of the OpenTherm audit go into RC3: "Hele voorstel". This task holds A2 and A6 of the audit. The text is by otgw-architect, who read the code on origin/dev 3da46a86e. Nothing has been run yet: the defects are found by reading, so criterion #1 is the proof that the defect exists.

Notes:
- The PIC repeats without a limit. Three is a deliberate difference: a boiler that is away must not get a lock-out reset much later.
- The answer code (accepted or refused) is B6 of the audit, after RC3.
- Never send RR=1 to a boiler of a household as a test.

Definition of done, next to the project default:
- The new or changed tests fail on the code before the fix and pass on the fix; both results are in the notes with the commit hash.
- All test files that cut code from the changed files are green, `python evaluate.py --quick` shows no new FAIL.
- Image size and static RAM before and after are in the notes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real relay code, first red on the old code: with `OT=8.5` a thermostat write of 15.0 goes to the boiler as 8.5, and the thermostat gets a Write-Ack with 8.5.
- [ ] #2 Without OT= the write passes unchanged. A thermostat that already writes 8.5 is not marked as changed. The read keeps working as before.
- [ ] #3 Host test, first red on the old code: `RR=abc`, `RR=-1` and `RR=257` are refused with SE, SE and OR, and no frame is queued. `RR=0` to `RR=255` are sent as before.
- [ ] #4 Host test, first red on the old code: after `RR=1` with a lost answer the same request goes out again, at most 3 times in total, and then a line in the log says that the boiler did not answer.
- [ ] #5 The repeating stops at a Write-Ack with the same request code, at Data-Invalid and at Unknown-DataID. A new RR= replaces a waiting one, and a mode change clears it.
- [ ] #6 While a request is repeated, the status frame (MsgID 0) keeps going out on time.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, typed in the coordinator session, 2026-12-26 15:18: "Pak 3868,3869,3741 en 3742 plus 3767, 3754 en 3769. 1. Ja, de echte fouten moeten er opgelost worden, dus pak ze. En het geheugen ook. Zorg dan dat ze in RC3 meekomen." "1." answers the coordinator's question about TASK-3877 and TASK-3878, as passed on by the coordinator (15:21): both go into RC3.
<!-- SECTION:NOTES:END -->
