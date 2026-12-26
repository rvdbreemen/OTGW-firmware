---
id: TASK-3868
title: >-
  OT-Direct: "Set stored response" on the web page sends a response modifier
  (RM=) instead of a stored response (SR=)
status: Done
assignee:
  - '@otgw-heap'
created_date: '2026-12-25T19:53:43Z'
updated_date: '2026-12-26T22:26:43Z'
field_updated_at:
  status: '2026-12-26T09:55:16.331Z'
  assignee: '2026-12-26T02:40:55.030Z'
  content: '2026-12-26T22:26:43.334Z'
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
  - at: '2026-12-26T02:40:55Z'
    from: To Do
    status: In Progress
  - at: '2026-12-26T09:55:16Z'
    from: In Progress
    status: Done
    checked: {ac: [1, 2, 3, 4]}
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
- [x] #1 A host test on the real handler sends action=sr with a msgid and a value: red on the old code (RM= is queued), green on the fix (SR=<msgid>:<value> is queued)
- [x] #2 The same test shows that action=rm still queues RM=<msgid>:<value>, and that cr, cm, ui and ki queue the same commands as before
- [x] #3 Every other place where two results of argCompat(), headerCompat(), hostHeaderCompat() or uriCompat() are used at the same time is looked for; the list, or the fact that there is none, is in the notes
- [x] #4 The build passes and evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Make the overrides route keep the action before it reads the value; the cause goes in TASK-3869.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 otgw-docs: the coordinator gives this task to otgw-heap, after TASK-3866.

Landed as beta.939. Cause: argCompat() returned one static buffer, so the action text was the value text by the time it was compared, and every request became RM=. Criterion 3, by reading every use: only the overrides route used two results at once. BLE roster: idx is a number before mac is read; Origin and Referer are copied; the settings route and the file explorer read one after the other; upgradepic copies. Host test: 1 of 5 red on the old code, 5 of 5 green. Not changed: a msgid that is not a number is read as 0. Evidence OTGW-field-data/_evidence/task-3868/.

Size, measured on the full build of beta.944 against beta.934, the eight RC3 tasks together: image 2365728 B, the same; static RAM 221020 B, 768 B lower.

Bench by otgw-bench-unit2, 2026-12-26 22:57 to 23:23, on an OTGW32 without PSRAM with RC3 (2.0.0-beta.999+e3f3b88, app sha256 4855f2996424bd0c4e3da9ab569819577101e5f3ee5cf171a91ab0450400db1c; app only, the web files were of beta.803), SAT off, no boiler, no thermostat, one run. REST action=sr runs as SR=, is listed under response and not under modify, 3 of 3 values; CR=18 clears it. Evidence: ledger of 2.0.0-beta.999+e3f3b88 (23:24 and 23:25), OTGW-field-data/bench-unit2/rc3. Output read by otgw-docs, no tick.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Set stored response stores a response again. #1 and #2: test_otd_override_action_3868.py, 1 of 5 red on the old code, 5 of 5 green. #3: list in the notes. #4: full build rc 0, evaluate.py --quick 0 FAIL. Bench: OTGW-field-data/_builds/2.0.0-beta.944+10f66d4.md. On an OTGW32 action=sr for MsgID 57 with 0A0B is listed under response and not under modify. Commit 92125c645.
<!-- SECTION:FINAL_SUMMARY:END -->
