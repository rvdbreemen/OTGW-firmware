---
id: TASK-3709
title: >-
  DIYLESS board (boardmode 4): no software restart and no web update until the
  cause of GitHub #738 is known
status: Done
assignee:
  - '@claude'
created_date: '2026-12-22T11:57:54Z'
updated_date: '2026-12-31T08:47:00Z'
labels:
  - bug
  - safety
  - github
milestone: 2.0.4
dependencies: []
references:
  - 'https://github.com/rvdbreemen/OTGW-firmware/issues/738'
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
- [x] #8 The web pages tell a DIYLESS user to remove the power for 10 seconds and to update over USB, in English and in every translation; screenshots with a simulated board
- [x] #9 The manual, the API documentation and the known issues describe the behaviour on this board, and the warning about a crash or watchdog reset stays
- [x] #10 evaluate.py --quick shows no new FAIL; the build is green; the bench units .63 and .76 restart and update as before (ledger line). The behaviour on a real DIYLESS board is named as not verified by us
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

Fix after 32e49e03f (2026-12-22, question of otgw-architect): a fixed WiFi address was lost at the end of the setup portal on a DIYLESS board, found by reading the source, not measured. WiFiManager switches the station off for its portal, Arduino's NetworkInterface::destroyNetif() then clears the static-IP bit and the next STAClass::connect() starts DHCP. The restart that set the address again is gone on this board; every other board still restarts there. The address block of startWiFi() is now applyWifiStaticIp() and loopWifiPortal() calls it after it deleted the portal. It is callable from Ethernet.ino for TASK-3713; switchToWiFi() is not touched here.

Red and green: test_portal_end_applies_the_static_ip_again fails on 32e49e03f because the address is missing after the portal, and passes on the fix; the same test builds a version without the call, and that one loses the address. test_diyless_no_restart_3709 26 of 26 on the fix.

Other boards: startWiFi() is used by every board. New test_static_ip_is_set_once_before_the_connect_and_dhcp_sets_none in tests/test_wifi_skip_portal.py runs the real startWiFi(): the address is set once, before the connect starts, and a DHCP board gets none. 39 of 39 on 32e49e03f and on the fix, so the moved block does the same. It goes red when startWiFi() does not make the call and when the call comes after WiFi.begin().

Older test adapted: the mutant 'stop' in test_diyless_no_restart_3709.py looked for the text after 's_wifiPortal = nullptr', which the new call moved. Only that search text changed. The mutant still puts the old defect in (a second stopConfigPortal() after process()) and the test still demands the CRASH line, so it is not weaker. test_wifi_skip_portal.py also cuts the moved function out of the source next to startWiFi().

Guard test (accepted by the coordinator, option A): test_update_manual_guard.py is red on this lane, 1 of 2, because the branch changes scripts/ota_flash.py and tests/test_ota_flash.py. In a throwaway clone where origin/dev points at the lane, as after landing, it is green, 2 of 2. The manual upload to a normal board stays: test_a_matching_image_goes_through, test_app_is_flashed_before_the_filesystem and test_normal_response_still_checks_the_hash in tests/test_ota_flash.py.

Bench agreement for .63 (plan and patch in OTGW-field-data/_comms/task-3707-diyless/bench3709/, approved by otgw-architect by reading, not compiled): a separate bench-only image, never on a lane, never released. Part A, the radio off and on with and without the call (also TASK-3713), when the coordinator gives the time. Part B, the portal end with and without the call, clears the stored WiFi of the unit and waits for Robert's own yes. Without part B the end of the portal stays unproven on a unit: the page back on port 80 and the services running without a restart. The refusals (409 of /ReBoot, /safeboot, /update) are proven by host tests only, also after the bench run. A real DIYLESS board is not tested.

AC8 evidence, page test with synthetic data and a simulated board, not a real DIYLESS board (otgw-webui, 5575a53de): diyless-power-cut-3709 22 of 22 green and 22 of 22 red on the web files of 32e49e03f; screenshots before and after and the dialog texts in five languages in OTGW-field-data/_comms/task-3707-diyless/shots/, looked at by otgw-dev and the coordinator. AC8 is ticked when the page code is on this branch and its tests ran on the combined tree.

Rebased for the 2.0.0 candidate on 370c3dc57 (beta.738), branch lane/task-3709-rc, 2026-12-22: firmware beta.741, fixed address after the portal beta.742, web page beta.743 (5575a53de by otgw-webui, was beta.734). Both sides kept in v2.js and in the four language files where TASK-3690 added a line at the same place. The page reads device/info at the click for Reboot, Update and Reset Wireless; labels, hints, badges, the board dialog and the mismatch banner follow restart_needs_power_cut.

flash_otgw part for the public beta (2026-12-22): a small port of 5323f5523 (lane/ux-3394), --migrate only, because ADR-370 point 3 wants the web page, ota_flash.py and flash_otgw in one release. flash_otgw.sh and flash_otgw.bat read the answer of /ReBoot: on 409 they stop waiting, say that the settings apply after a power cut, and the closing text of --migrate no longer says that WiFi updates work. The rest of 5323f5523 (the same text for --update, which keeps the settings there) follows with TASK-3394 and is still on lane/ux-3394.

Evidence of the port: tests/test_flash_migrate_restore_retry.py, 16 tests. With the new tests on the old scripts (2960171a8) 3 fail: the .sh restore, the .bat restore and the .bat closing text. With the port all 16 pass. The fourth new test checks that a normal board keeps the old .bat text, green before and after. All against a fake unit and a fake esptool: not tried on a real DIYLESS board.

2026-12-23: public in 2.0.0-beta.750, 2026-12-23 07:03. No acceptance criterion ticked from this.

2026-12-23 otgw-docs, RC1 close-out on the coordinator's order. AC8: tests/webui/diyless-power-cut-3709.test.mjs rerun today, 22 of 22; screenshots in OTGW-field-data/_comms/task-3707-diyless/shots/. AC9: manual chapter 2, docs/api/README.md and openapi.yaml describe the behaviour, and the release notes keep the crash, watchdog and reset button warning. AC10 left open for the bench-tester: evaluate.py --quick 0 failed and build green on 16e6e0871, OTA on .63 and .76 with settings unchanged (ledger 750, 23:43); no explicit restart line for .63 found. Not verified by us: a real DIYLESS board.

2026-12-23 bench-tester: AC10 ticked on 2.0.0-beta.750+16e6e08 (contains ef096df23, d33a9123b, 5427e2201). Ledger 750: evaluate.py --quick 110 passed 0 failed on 16e6e0871 and build rc 0; OTA on .63 and .76 (22-12 23:43); /ReBoot on .76 (02:09) and 4x on .63 (23-12 09:02 line), crash log empty, settings equal. Not verified: a real DIYLESS board.

2026-12-23, after the landing on dev (710c63f40): tests/test_update_manual_guard.py is green. It was red on the lane because 8 lines in scripts/ota_flash.py refuse a DIYLESS board. That is covered by Robert's acceptance of ADR-370 (2026-12-22, interactive 18:44); every other board keeps the manual upload.

2026-12-30 16:55: moved from 2.0.2 to 2.0.3 - a real fault in the new MAC check (cable MAC vs chip MAC); Claude-ux-designer fixes the scripts and test now, test round after the 2.0.2 release. Task stays open.

2026-12-31 08:47 decision: lane/ux-3394 goes to 2.0.4 (test slot does not fit before the 2.0.3 build; not landed untested). 2.0.4 = TASK-3976 (+3992) + TASK-3394/3708/3709/3789.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1 to AC7: on a DIYLESS board no software restart, restart routes and web update refused, other boards unchanged, every restart caller listed by a test (tests/test_diyless_no_restart_3709.py, red on the old code, green on the fix).
AC8: the pages tell the user to remove the power and update over USB; diyless-power-cut-3709 22 of 22 on 2026-12-23, screenshots in OTGW-field-data/_comms/task-3707-diyless/shots/.
AC9: manual chapter 2, API documentation and known issues describe the behaviour; the crash, watchdog and reset button warning stays.
AC10: evaluate.py --quick 0 failed, build rc 0, OTA on .63 and .76, /ReBoot on both, settings equal (ledger 2.0.0-beta.750+16e6e08, ticked by the bench-tester).
Not verified: a real DIYLESS board; the end of the setup portal on a unit. Follow-up: TASK-3394 carries the flash_otgw --update text.
<!-- SECTION:FINAL_SUMMARY:END -->
