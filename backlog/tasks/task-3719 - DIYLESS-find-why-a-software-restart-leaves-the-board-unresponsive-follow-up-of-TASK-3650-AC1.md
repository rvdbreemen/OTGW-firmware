---
id: TASK-3719
title: >-
  DIYLESS: find why a software restart leaves the board unresponsive (follow-up
  of TASK-3650 AC1)
status: To Do
assignee: []
created_date: '2026-12-22T18:23:34Z'
updated_date: '2026-12-31T06:34:00Z'
labels: []
milestone: 2.1.0
dependencies: []
ordinal: 3686000
field_updated_at:
  content: '2026-12-29T23:26:29.368Z'
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3650 AC1, waived there by Robert on 2026-12-22 (interactive 19:20). The cause of GitHub #738 is not known. TASK-3709 (beta.743) only stops the gateway from restarting by itself on this board; a crash, a watchdog reset or the reset button can still leave it unresponsive. Also named here as the open safeboot hand-over gap of TASK-3650 AC4: the step to beta.743 from an older build can still be done over the web. Waits for the reporter log asked on GitHub #738.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Root cause of the stalled software restart on a DIYLESS board found and written down with file:line, separating facts from hypotheses
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone 2.0.1: Robert, typed at 20:05 on 2026-12-22, relayed by the coordinator, verbatim: "3. Ja taak 3719 naar 2.0.1".

2026-12-29 2.0.1 triage: GitHub issue #738 (https://github.com/rvdbreemen/OTGW-firmware/issues/738, software restart never completes on a DIYLESS rig, boardmode 4). This task (milestone 2.0.1) is the 2.0.1 mapping; TASK-3650 (2.1.0, In Progress) carries the wider restart-hang work.

2026-12-29 otgw-docs: for GitHub #738, TASK-3719 (2.0.1) carries the fix; TASK-3650 (2.1.0, In Progress) is the wider follow-up (restart hang, OTA/dead unit, safety).

2026-12-29 kept in 2.0.1 for now: investigate; fix if small, else move at triage (Robert 2026-12-29: 2.0.1 is a small, fast minor release).

2026-12-29 otgw-docs: moved out of 2.0.1 to 2.0.2 (moved out of 2.0.1 to keep it a minor, Robert 2026-12-29): investigated 2026-12-29 by otgw-dev-4, root cause NOT found, no small proven fix; next experiment is in TASK-3650; Robert wants 2.0.1 as a minor. Task stays open (To Do), AC1 (root cause) not met.

2026-12-29 otgw-dev-4 investigation facts (time-boxed, no root cause): doRestart() helperStuff.ino:1025 -> prepareForReboot() :931 -> delay(2000) -> platformRestart() :1063 = ESP.restart (platform_esp32.h:1081); the path never stops OT-Direct or parks the OT pins; g_rtcBoardHint (OTGW-firmware.ino:279-286) only distinguishes power-on vs soft-reset branch (earlyI2c = bootBoardModeHint()!=4 at :502; a soft reset skips probeProImu/0x26 disarm, :585-596 redoes it for non-DIYLESS only); the duty timer/RMT ISR stays active across reset, there is no shutdown hook. GitHub #738: every software restart hangs after the platformRestart line, cold power-on boots, no crashlog. TASK-3650 records hypotheses H1 early-boot hang and H2 IDF wifi shutdown stall; the reporter's serial-log request is unanswered. (path line numbers as reported by dev-4)

2026-12-31 06:33 Robert (DM 1588082258848387136, 07:37 local): (A) BlueFlame asks Crash-Evans via issue #754/#738 + Discord for a 2.0.2 confirmation (#754) and loginformation (#738); (B) then the team continues; issues are updated with status; TASK-3719 is assigned to Claude-dev-2 for timeboxed research/next safe experiment.
<!-- SECTION:NOTES:END -->
