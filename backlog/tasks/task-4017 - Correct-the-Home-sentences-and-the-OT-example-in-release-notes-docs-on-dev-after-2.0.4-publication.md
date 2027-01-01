---
id: TASK-4017
title: >-
  Correct the Home sentences and the OT= example in release notes/docs on dev
  after 2.0.4 publication
status: To Do
assignee: []
created_date: '2026-12-31 21:58'
updated_date: '2027-01-01T04:54:00Z'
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

2027-01-01 Claude-docs, left over from TASK-4007 part 2 (landed on dev as e9f2e2b12):
(1) ch12 EN and NL, row Flash and memory: 'Newer boards can have PSRAM' becomes 'Some boards have PSRAM' / 'Sommige printen hebben PSRAM', as in README and ch11.
(2) ch11 11.8 EN does not name the memory and MQTT measurements without PSRAM that the NL text has.
(3) After Q53 (which module is on the new OTGW32 boards). Read in the code, not tested on a board: N8R2 uses its PSRAM; N8R8 is expected to run without PSRAM (ADR-357); an ESP32-S3FH4R2 has flash and PSRAM in the chip and is taken for a LOLIN module, so with Hardware board on Auto-detect OT-Direct does not start by itself. In that last case the start-up paragraph in ch11 changes and a firmware task is needed.

2027-01-01 04:54 Claude-docs: of the changes on dev (after publication, within TASK-4017): notes in tag 57321a2a5 wrong or missing, covered by the release body: (1) override label works in all three views - wrong: the heating setpoint has it only in Mission control; (2) phone: row with values is below the drawing, not at the top; (3) missing: fixed IP in gateway + choice 1 (tool may stop with 'The unit did not come back'); (4) missing: OT= not in list and no Home label on OTGW32/DIYLESS; (5) missing: SAT on -> System shows SAT target, room setpoint override has no label there; also no label when Home shows room temperature from another SAT source; (6) capture tool missing under Not covered; (7) --settings-from stops when the tool cannot ask. Capture tool condition (macOS/Linux) is in body and announcements.
<!-- SECTION:NOTES:END -->
