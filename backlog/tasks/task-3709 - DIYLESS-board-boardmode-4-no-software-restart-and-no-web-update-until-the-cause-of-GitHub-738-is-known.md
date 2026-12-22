---
id: TASK-3709
title: >-
  DIYLESS board (boardmode 4): no software restart and no web update until the
  cause of GitHub #738 is known
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-22T11:57:54Z'
updated_date: '2026-12-22T12:30:13Z'
labels:
  - bug
  - safety
  - github
milestone: 2.0.0
dependencies: []
references:
  - https://github.com/rvdbreemen/OTGW-firmware/issues/738
priority: high
ordinal: 3680000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On a DIYLESS board (boardmode 4) every software restart in the evidence of GitHub #738 leaves the unit silent until the power is removed, and the boiler can fire during that time (TASK-3650). The cause is not known. Until it is, this board gets no automatic restart and no restart or web update from the page. Users are told to remove the power for 10 seconds and to update over USB. All other boards stay exactly as they are.

Robert, 2026-12-22 (interactive, recorded 12:35, relayed by the coordinator): "A. Beveiligen, stable wacht niet (Recommended)". It replaces his milestone choice of that morning: the 2.0.0 stable no longer waits for the cause of #738.

Scope: measures A and B plus the warning of OTGW-field-data/_comms/diyless-restart-measures-20261222.md (otgw-architect). Not in scope: C (deeper reset), D (power-on path) and E (early task watchdog).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 On a DIYLESS board the nightly restart, the dead-link restart and the restart after reconnect failures do not happen; the WiFi paths keep reconnecting. Host test per path on the real code, red on f3b0cc6f7 and green on the fix
- [ ] #2 On a DIYLESS board /ReBoot and POST /safeboot are refused without a restart, and /ResetWireless clears the WiFi settings without a restart. Host test per route, red then green
- [ ] #3 On a DIYLESS board a web update (firmware, filesystem, or a POST without a file) is refused before anything is written to flash or RTC memory and before the filesystem is unmounted. Host test, red then green
- [ ] #4 After the first WiFi setup a DIYLESS board does not restart by software; how it goes on is agreed with otgw-architect. Host test, red then green
- [ ] #5 The reporter has a hidden way to restart for tests, behind the normal login; it is not in the web page or the manual
- [ ] #6 Every other board behaves as before: the same tests on the OTGW32, the Classic S3 Mini and the S3 Mini Pro record the same calls on the old and the new code
- [ ] #7 A test lists every caller of the restart functions and goes red when a new one appears
- [ ] #8 The web pages tell a DIYLESS user to remove the power for 10 seconds and to update over USB, in English and in every translation; screenshots with a simulated board
- [ ] #9 The manual, the API documentation and the known issues describe the behaviour on this board, and the warning about a crash or watchdog reset stays
- [ ] #10 evaluate.py --quick shows no new FAIL; the build is green; the bench units .63 and .76 restart and update as before (ledger line). The behaviour on a real DIYLESS board is named as not verified by us
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan v1: OTGW-field-data/_comms/task-3707-diyless/plan-v1.md, with otgw-architect for a second read. No code before that read, no compiler or test run before the coordinator opens the slot.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan review (2026-12-22): otgw-architect approved the plan with changes, all taken over; otgw-webui wrote the page texts and makes the page code on lane/task-3709-ui. Plan, reviews and texts: OTGW-field-data/_comms/task-3707-diyless/.

Condition of otgw-architect, agreed by the coordinator: going on without a restart after the first WiFi setup needs a bench run on .63 with the rule forced to true, from an empty WiFi store (web page, telnet, MQTT, web socket, and reconnect after the access point was away). That is a separate test build, never released.

Found while answering otgw-architect: an uploaded settings.ini applies at the next boot, so RAM still says mode 0 after a USB update and a restored backup; the restart would have been accepted. The upload now looks for board mode 4 in the file (state.hw.bDiylessUploaded). flash_otgw --migrate now reads the answer of /ReBoot and asks for the power cut on a 409.

Risks that stay, also for the release notes: (1) a USB update of the web files clears the board choice; until DIYLESS is chosen again and the power is removed, the unit is not recognised and can restart; (2) a crash or watchdog reset can still leave the board silent; (3) the restart links of the WiFi setup portal page itself (WiFiManager) are not covered; (4) not known: whether the board comes back from the reset at the end of a USB flash or from its reset button.
<!-- SECTION:NOTES:END -->
