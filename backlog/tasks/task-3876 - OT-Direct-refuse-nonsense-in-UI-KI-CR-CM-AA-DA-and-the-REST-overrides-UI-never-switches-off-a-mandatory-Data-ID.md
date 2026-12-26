---
id: TASK-3876
title: >-
  OT-Direct: refuse nonsense in UI=, KI=, CR=, CM=, AA=, DA= and the REST
  overrides; UI= never switches off a mandatory Data-ID
status: In Progress
assignee:
  - '@otgw-dev'
created_date: '2026-12-25T23:01:25Z'
updated_date: '2026-12-26T09:39:46Z'
field_updated_at:
  content: '2026-12-26T07:20:49.071Z'
  status: '2026-12-26T09:39:46.412Z'
  assignee: '2026-12-26T09:39:46.412Z'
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
ordinal: 3832000
workflow_history:
  - at: '2026-12-25T23:01:29Z'
    status: To Do
  - at: '2026-12-26T09:39:46Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Several OT-Direct commands read their number with atoi(). `UI=abc` and `UI=256` become 0 and switch off the status request (MsgID 0). `UI=1` stops the refresh of MsgID 1. A stored UI= mark does this again after every start. The REST call for overrides has two faults of the same kind: `msgid=abc` becomes 0, and a hexadecimal value without letters, such as 0100, is read as decimal.
The PIC (gateway.asm 6.6): UnknownDataID :4848 takes 1 to 127 (0 or above 127 is BV, no number SE, above 255 OR, text after the number SE); MandatoryID :3383 lifts the mark of 0, 1, 3, 14, 17 and 25 again at the next request.

Robert, interactive in the coordinator session, 2026-12-25 23:48, on the question which findings of the OpenTherm audit go into RC3: "Hele voorstel". This task holds A1 and A3 of the audit. The text is by otgw-architect, who read the code on origin/dev 3da46a86e. Nothing has been run yet: the defects are found by reading, so criterion #1 is the proof that the defect exists.

Notes:
- Use the existing `otdPicDecimalArg()`; no second parser. For #5 the REST code sends the byte form `SR=18:1,0`; the text command SR= itself does not change (TASK-441).
- Not in this task: PM= (already strict), RR= (New 3), and DA= with a mandatory ID: a user who sends DA=1 asks for it, and it lasts until the next start.

Definition of done, next to the project default:
- The new or changed tests fail on the code before the fix and pass on the fix; both results are in the notes with the commit hash.
- All test files that cut code from the changed files are green, `python evaluate.py --quick` shows no new FAIL.
- Image size and static RAM before and after are in the notes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real command code, first red on the old code: `UI=0`, `UI=abc`, `UI=256` and `UI=5x` are refused with the code the PIC gives (SE, OR or BV); no mark is stored and every schedule entry keeps its state.
- [ ] #2 `UI=` with 1, 3, 14, 17 or 25 answers as the PIC (`UI: 1`), but stores no mark and leaves the schedule entry on. `UI=` with another ID works as before.
- [ ] #3 A stored list that already holds a mandatory ID, for example "0,1,27", restores only 27 at start.
- [ ] #4 KI=, CR=, CM=, AA= and DA= refuse text, a number above 127 and text after the number, and then change nothing. Valid values, including 0 for KI=, CR= and CM=, give the same answer as before.
- [ ] #5 REST overrides: `msgid` other than 1 to 3 digits up to 127 gives 400 and queues nothing. `action=sr&msgid=18&value=0100` gives the thermostat 0x0100, and 0014 gives 0x0014, followed in the test up to the answer frame. `action=rm` keeps its hexadecimal value.
- [ ] #6 TP= refuses text, a missing number and text after a number with SE, and then sends nothing to the boiler. Host test on the real command code, first red on the old code. Well-formed TP= commands, such as those of SAT, work as before.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
#6 added. Robert, interactive in the coordinator session, 2026-12-26, about 08:13, passed on by the coordinator: "TP= weigeren (Aanbevolen)". Text by otgw-dev. Without this check `TP=11:5=abc` writes 0 to a boiler parameter (read in the code, not run).
<!-- SECTION:NOTES:END -->
