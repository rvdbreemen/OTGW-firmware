---
id: TASK-3911
title: >-
  SAT: no false setpoint mismatch warning while the boiler confirms every target
  (GH #751, instead of PR #752)
status: In Progress
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-27T09:32:12Z'
updated_date: '2026-12-27T10:02:31Z'
field_updated_at:
  status: '2026-12-27T10:02:29.061Z'
  content: '2026-12-27T10:02:31.358Z'
labels:
  - github
  - pr
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3867000
workflow_history:
  - at: '2026-12-27T09:32:21Z'
    status: To Do
  - at: '2026-12-27T10:02:29Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GitHub issue #751 and pull request #752, both by dafik, against dev. Head read on 2026-12-27: 4b57b326f, on 329b43194.

The report: on an Original OTGW with PIC firmware 6.8, SAT in PWM showed setpoint_mismatch on beta.883, although the boiler had acknowledged the current setpoint several times in between. SAT compares every 30 s; when the target changes often, three checks in a row can each see a different value.

The review by otgw-dev-2 (2026-12-27, 10:41, by reading the code) says: the cause in the report is right, no control decision reads the warning, but the pull request is heavy for a warning (new fields in every queue item, 128 B of heap according to the author), works on the Original OTGW only, leaves the topic sat/setpoint_sync with the same weakness, and clashes with RC5. Its advice is a simpler repair: compare the target with the written value in satOnBoilerCsFrame(), which already sees every MsgID 1 frame.

Robert, interactive in the coordinator session, 2026-12-27, 10:58, to the question when to repair it that way without merging the pull request: "In RC5". By otgw-dev-2, as beta.1032. The pull request is not merged.

https://github.com/rvdbreemen/OTGW-firmware/issues/751

https://github.com/rvdbreemen/OTGW-firmware/pull/752
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test with a target that changes often while the boiler acknowledges each one shows the false warning on the old code and none on the new code, for the Original OTGW and for the OTGW32
- [ ] #2 The warning still comes, after the same time as before, when the boiler does not get the target; a host test shows it
- [ ] #3 A pause with a target below 1 °C, where the timer is not cleared, is tried in a host test; when it gives a false warning it is repaired too
- [ ] #4 The MQTT topic sat/setpoint_sync no longer gives the same false message, or the notes say why it stays
- [ ] #5 The notes show with file:line that heating control, commands and safety checks do not change
- [ ] #6 The queue items get no extra fields, and static RAM stays within the limit, measured on the build
- [ ] #7 Bench on an Original OTGW with an ESP32-S3 module and on an OTGW32: no warning while every target is acknowledged, and a warning when the boiler does not get it
- [ ] #8 The affected tests pass and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-27, otgw-docs: title, description and criteria rewritten by order of the coordinator (11:00), because the task is now the repair and no longer the review of the pull request. None of the old criteria was ticked. The old sixth criterion, a merge only after a yes of Robert, lapsed because the pull request is not merged.
<!-- SECTION:NOTES:END -->
