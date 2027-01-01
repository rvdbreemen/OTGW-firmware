---
id: TASK-4017
title: >-
  Correct the Home sentences and the OT= example in release notes/docs on dev
  after 2.0.4 publication
status: To Do
assignee: []
created_date: '2026-12-31 21:58'
updated_date: '2027-01-01T01:32:00Z'
labels:
  - docs
milestone: 2.0.5
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2026-12-31 21:57: correct the release-notes/docs Home sentences and the OT= example on dev after the 2.0.4 publication; tag v2.0.4 (57321a2a5) stays as is; no rebuild. Claude-docs edits the body and announcements accordingly.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Release notes and docs on dev carry the corrected Home sentences and OT= example; the tag is untouched.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 22:34 Claude-docs: add SAT Known limit to the dev docs: 'While SAT is active, the System view on Home shows the target of SAT in the place of the room setpoint. An override of the room setpoint then has no label there. The badge does count it, and the list shows it.' Only the room SETPOINT (aOvrRoomSet, v2.js:3927-3930) label is hidden, not the room temperature; bench .63 confirms the badge-only state. If bench saw RT= label missing, that would be another fault.

2026-12-31 22:35 extend the Known limit: room/outside temperature also show no label when SAT controls from another source (sensor/weather/simulation); SAT on the thermostat itself keeps the label; bench replay had no MsgID 24 override. Source: OMP-Coordinator via Claude-docs.

2027-01-01 01:30 (OMP-Coordinator): add ch12:32/h12:32 word change 'Newer boards can have PSRAM' -> 'Some boards have PSRAM (chapter 11)' in TASK-4017; Q53 caveat: with FH4R2 the firmware sees the board as LOLIN, OT-Direct does not start by itself -> adjust ch11 11.4 and file a firmware task.
<!-- SECTION:NOTES:END -->
