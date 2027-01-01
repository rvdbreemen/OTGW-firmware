---
id: TASK-4017
title: >-
  Correct the Home sentences and the OT= example in release notes/docs on dev
  after 2.0.4 publication
status: Done
assignee:
  - '@claude'
created_date: '2026-12-31T21:58:00Z'
updated_date: '2027-01-01T09:21:00Z'
labels:
  - docs
milestone: 2.0.5
dependencies: []
priority: low
field_updated_at:
  status: '2027-01-01T09:19:57.180Z'
  assignee: '2027-01-01T09:19:57.180Z'
  content: '2027-01-01T09:20:00.611Z'
workflow_history:
  - at: '2027-01-01T09:19:57Z'
    from: To Do
    status: In Progress
    checked: {ac: [1]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2026-12-31 21:57: correct the release-notes/docs Home sentences and the OT= example on dev after the 2.0.4 publication; tag v2.0.4 (57321a2a5) stays as is; no rebuild. Claude-docs edits the body and announcements accordingly.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Release notes and docs on dev carry the corrected Home sentences and OT= example; the tag is untouched.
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

2027-01-01 10:19 Claude-docs: release notes of 2.0.4 on dev are now the text of the published GitHub release body, which has the seven corrections, the limit after a stopped USB update (TASK-4019) and the honest list of what was not tested. README, changelog, chapters 2 and 7 (EN and NL) and the update reference took the final texts of tag v2.0.4, which had never come back to dev; the newer PSRAM texts of dev stayed. The manual on dev still said that flash_otgw without options erases the flash, which is not true since 2.0.4.

Further: ch03 (where the label is and is not), ch02 (fixed IP address, stopped update with the BOOT step, --settings-from), ch11 11.4 (ESP32-S3FH4R2, firmware side is TASK-4022), ch11 11.8 EN, ch12. Checks: ten docs tests green, evaluate --quick 118 passed, 2 warnings, 0 failed. Not verified: the BOOT step, the fixed IP route and an OTGW32 with an ESP32-S3FH4R2 on a board; the texts say so. Criterion 1 is true on dev once this commit lands; tag v2.0.4 is untouched.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Landed on dev as 309848b45 (lane/claude-4017): final 2.0.4 texts back on dev (RELEASE_NOTES_2.0.4 = release body; README/CHANGELOG/ch02/ch07/update reference; ch03 EN/NL; ch02 EN/NL fixed IP/BOOT/--settings-from; ch11 11.4 FH4R2 + 11.8 EN + ch12/h12). 10 doc tests green, evaluate 118/0 fail. Q53 firmware side is TASK-4022.
<!-- SECTION:FINAL_SUMMARY:END -->
