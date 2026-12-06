---
id: TASK-2938
title: >-
  OT-Direct TT=/TC= field check: thermostat shows the override and raises CH
  demand (follow-up of TASK-1718 AC3)
status: In Review
assignee: []
created_date: '2026-11-20T01:17:00Z'
updated_date: '2026-12-06T22:20:43Z'
labels:
  - otdirect
  - field
milestone: 2.1.0
dependencies: []
ordinal: 1069000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Field part of TASK-1718 AC3, waived for 2.0.0 by Robert (2026-11-09, relayed by the coordinator; recorded in commit 8f1e3f4b4 and as a known issue in docs/releases/RELEASE_NOTES_2.0.0-draft.md:351). The fix (beta.142) answers the thermostat's MsgID 9 READ with the TT=/TC= value. tjfs's beta.161 capture (OTGW-field-data/tjfs/2026-11-09_2.0.0-beta.161+45dadcf, TT=21.5 at 10:09:47, TT=0 at 10:10:40) has no thermostat MsgID 9 READ at all: the only MsgID 9 frame is the gateway's own R 00090000 -> B C0090000 at 09:58. So that thermostat never asks for the override and cannot show it. Needs a thermostat that reads MsgID 9 in OT-Direct gateway mode.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A field or bench capture in OT-Direct gateway mode with TT= active shows the thermostat's MsgID 9 READ answered with the override value
- [ ] #2 The same capture shows the thermostat taking over the setpoint and raising CH demand (MsgID 0 master status bit 0)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: task file ACs need capture with a thermostat reading MsgID 9; fix in beta.142 per task; parent TASK-1718 waiver 8f1e3f4b4. Commits: 8f1e3f4b4, 35cf7ef53. Reason for In Review: Fix merged; remaining ACs need a field capture with such a thermostat. Remaining: Capture of MsgID 9 READ answered, CH demand raised. Per Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom."
<!-- SECTION:NOTES:END -->
