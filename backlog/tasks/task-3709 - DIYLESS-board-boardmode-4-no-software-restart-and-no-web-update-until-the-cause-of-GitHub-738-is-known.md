---
id: TASK-3709
title: >-
  DIYLESS board (boardmode 4): no software restart and no web update until the
  cause of GitHub #738 is known
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-22T11:57:54Z'
updated_date: '2026-12-22T13:50:36Z'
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
- [x] #1 On a DIYLESS board the nightly restart, the dead-link restart and the restart after reconnect failures do not happen; the WiFi paths keep reconnecting. Host test per path on the real code, red on f3b0cc6f7 and green on the fix
- [x] #2 On a DIYLESS board /ReBoot and POST /safeboot are refused without a restart, and /ResetWireless clears the WiFi settings without a restart. Host test per route, red then green
- [x] #3 On a DIYLESS board a web update (firmware, filesystem, or a POST without a file) is refused before anything is written to flash or RTC memory and before the filesystem is unmounted. Host test, red then green
- [x] #4 After the first WiFi setup a DIYLESS board does not restart by software; how it goes on is agreed with otgw-architect. Host test, red then green
- [x] #5 The reporter has a hidden way to restart for tests, behind the normal login; it is not in the web page or the manual
- [x] #6 Every other board behaves as before: the same tests on the OTGW32, the Classic S3 Mini and the S3 Mini Pro record the same calls on the old and the new code
- [x] #7 A test lists every caller of the restart functions and goes red when a new one appears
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

Moved on the coordinator's order onto lane/b2-train 58058bbe6 (beta.732), without TASK-3703. The flash_otgw part went to otgw-ux-designer (lane/ux-3394) as a patch and lands separately.

Evidence (2026-12-22, MSVC, one process at a time, src on 58058bbe6 plus this change; logs in OTGW-field-data/_comms/task-3707-diyless/tests/on-58058bbe6/): tests/test_diyless_no_restart_3709.py 25 of 25 green on the new code; on the src of 58058bbe6 20 failures, all in the DIYLESS and WiFi supervisor classes, while the class for the other boards is green on both. The first run on f3b0cc6f7 gave the same result.

Evidence, neighbours: test_ota_flash 50, test_reboot_listener_and_reason 5 (1 skipped, needs a build tree), test_wifi_deadlink 32, and 47 more test files that touch the same source files: all exit code 0. evaluate.py --quick: 110 passed, 0 warnings, 0 failed.

AC7: a doRestart() call added to a copy of s0PulseCount.ino turns test_no_new_restart_path red; the real tree is green.

AC5: /ReBoot?force=1 restarts after the normal login check (test_reboot_is_refused_and_force_restarts); git grep finds force=1 nowhere in docs, README or the web files.

Not verified: the build, every bench unit, and a real DIYLESS board. AC8, AC9 and AC10 stay open: the page code is on lane/task-3709-ui, and otgw-docs has the new known issue text ready for the first build with this change.

Correction of the evidence note above: 49 more test files, not 47.

Correction of the evidence (2026-12-22): tests/test_update_manual_guard.py was green before the commit but is red on 32e49e03f, 1 of 2 (test_branch_does_not_edit_them). It compares HEAD with origin/dev, so it could not see the uncommitted change. It names scripts/ota_flash.py and tests/test_ota_flash.py. The guard belongs to TASK-3241 (Robert 2026-12-03: the manual binary upload stays) and is empty again once a change is on dev. The change only adds a refusal for a DIYLESS board; every other board uploads as before. Not changed and not waived here: put to the coordinator.

Manual chapter 2 (en, nl) now also says how the board choice DIYLESS takes effect, and docs/MANUAL.md is regenerated with scripts/build_manual.py; test_manual_generated 4 of 4 and test_manual_sat_commands 6 of 6 green. AC9: otgw-docs puts the new known issue text and the update line in the notes of the next beta that carries this change; that part is open until then.
<!-- SECTION:NOTES:END -->
