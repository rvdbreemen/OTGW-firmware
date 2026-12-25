---
id: TASK-3868
title: >-
  OT-Direct: "Set stored response" on the web page sends a response modifier
  (RM=) instead of a stored response (SR=)
status: To Do
assignee: []
created_date: '2026-12-25T19:53:43Z'
updated_date: '2026-12-25T19:53:53Z'
field_updated_at:
  content: '2026-12-25T19:53:53.566Z'
labels:
  - otdirect
  - rest
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3824000
workflow_history:
  - at: '2026-12-25T19:53:47Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Who chooses "SR, Set stored response" in the OT-Direct overrides on the web page, or sends POST /api/v2/otdirect/overrides?action=sr, gets the command RM= instead of SR=. The gateway then changes answers of the boiler instead of storing an answer of its own. Found by reading the code of 3e6b7e4b6; not run yet.

Cause: actionRaw and valRaw (handler of overrides in restAPI.ino, about lines 801 to 813) point to the same static buffer of argCompat() (webServerCompat.h:242-249). After argCompat("value") the buffer holds the value, so the comparison with "sr" is never true and the prefix is always RM=. The comment above argCompat() warns for exactly this.

action=rm works, because RM= is what comes out anyway. The actions cr, cm, ui and ki read no value and are not affected.

Source: OTGW-field-data/_comms/voorstellen_ruimte_2026-12-25.md; otgw-docs read the same lines on 9c7c1da87.

Robert, interactive in the coordinator session, 2026-12-25, about 20:50: "Bug + A1/A3/A6 (Aanbevolen)". Before RC3.

Point A1 of TASK-3869 takes the shared buffer away and would also cure this. This task has its own test, so that the cure does not depend on it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test on the real handler sends action=sr with a msgid and a value: red on the old code (RM= is queued), green on the fix (SR=<msgid>:<value> is queued)
- [ ] #2 The same test shows that action=rm still queues RM=<msgid>:<value>, and that cr, cm, ui and ki queue the same commands as before
- [ ] #3 Every other place where two results of argCompat(), headerCompat(), hostHeaderCompat() or uriCompat() are used at the same time is looked for; the list, or the fact that there is none, is in the notes
- [ ] #4 The build passes and evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 otgw-docs: the coordinator gives this task to otgw-heap, after TASK-3866.
<!-- SECTION:NOTES:END -->
