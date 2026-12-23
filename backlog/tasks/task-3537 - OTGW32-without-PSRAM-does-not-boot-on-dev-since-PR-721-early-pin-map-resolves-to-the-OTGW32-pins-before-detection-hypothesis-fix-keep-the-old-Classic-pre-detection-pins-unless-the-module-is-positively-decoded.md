---
id: TASK-3537
title: >-
  OTGW32 without PSRAM does not boot on dev since PR 721: early pin map resolves
  to the OTGW32 pins before detection (hypothesis, fix = keep the old Classic
  pre-detection pins unless the module is positively decoded)
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-18T05:06:14Z'
updated_date: '2026-12-23T07:50:27Z'
labels:
  - bug
  - otgw32
  - boot
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1457000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench unit .76 (OTGW32, eFuse: no in-package flash, no PSRAM) runs beta.642, but plain origin/dev 9785ad4a2 (beta.657) and the 3521 lane build never reach the network (no ARP entry); bisect so far: the aggregate code diff 642..b5f85a962 holds no boot/WiFi/FS change (only SAT and web UI), PR 721 (41a4dc825) holds all boot changes. HYPOTHESIS, NOT PROVEN: comboActivePinMap() (OTGW-firmware.h) now returns the OTGW32 map for every non-LOLIN module before detection, where 642 used the Classic pins; the early Wire.begin, 0x26 watchdog disarm and LED init then run on OTGW32 pins before startWiFi. Cause stays a hypothesis until .76 boots the fixed build.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 DIYLESS is unchanged: a module positively decoded as ESP32-S3FH4R2 still gets the DIYLESS/Classic handling; host test
- [x] #2 Bench (bench-tester, OTA on .76 from the previous test build, settings snapshot first): the fixed build boots, gets on the network, settings are unchanged, the crash log is empty, and the boot count rises only by 2 for the update and 1 for one requested reboot
- [ ] #3 Full tests/run_tests.py and evaluate.py --quick show no new failure
- [x] #4 A unit without PSRAM boots with the early board-mode hint read from RTC memory and no NVS access before LittleFS; evidence: warm-boot canary n=1 on both bench units, host test red on the old code and green on the fix
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence so far (2026-12-18). Bench unit .76 (OTGW32): beta.642+cac1f86 boots and answers; plain origin/dev 9785ad4a2 (beta.657) and the lane build dfea569 (beta.660) never get on the network (no ARP entry). Bisect build b5f85a962 (dev right before PR 721, beta.651) was built, not flashed. The aggregate code diff cac1f86..b5f85a962 holds only SATcontrol.ino, SATcurveTune.h and web UI files: no boot, WiFi, file-system or partition change. All boot changes of the range are PR 721 (41a4dc825). eFuse of .76 (read-only esptool pass by the bench-tester): PKG_VERSION 0, no in-package flash, no PSRAM; BLK1 words 2..5 0x00000000 0x03080000 0xa4214800 0x7000c408. The firmware's earlier chip estimate said FN4: that mismatch is unexplained.

HYPOTHESIS, NOT PROVEN: PR 721 changed comboActivePinMap() (OTGW-firmware.h, auto branch): '!isLolinModule() -> COMBO_MAP_OTGW32' now applies before detection, where beta.642 returned COMBO_MAP_CLASSIC until the PIC/OT-Direct probe settled. So on an OTGW32 the early Wire.begin, the 0x26 watchdog disarm (WatchDogEnabled(0), readExtWatchdogResetFlag) and the LED ledc init run on the OTGW32 pins (I2C 18/17, LED 2/8, button 0) instead of the Classic pins (35/36, 16/4, 18) before startWiFi. No mechanism that blocks or panics was found by reading (the 0x26 write to an absent chip is a NACK, no loop); the cause is therefore a hypothesis until a unit boots the fixed build. A USB boot log of the dev build on .76 would show the last boot line and settle it.

Fix (minimal, keeps DIYLESS and the N8R8 protection of TASK-3528): comboActivePinMap() returns the OTGW32 map before detection only when the eFuse positively says octal PSRAM (platformModulePsramOctal()); every other module keeps the beta.642 behaviour. Boardmodes 1-4 are untouched. Host test tests/test_combo_pinmap_before_detection.py cuts the REAL comboActivePinMap() and isLolinModule() from OTGW-firmware.h and compiles them with the real module_kind.h (13 cases incl. the .76 eFuse words): red on 9785ad4a2 (4 cases return map 0 instead of Classic), green with the fix; tests test_board_profile_diyless (harness stub for platformModulePsramOctal added), test_otd_diyless_pinmap, test_board_profile_equivalence, test_platform_module_kind green. LIMIT: the host test proves the decision, not that the unit boots. Risk class A (boot path of every OTGW32; I did not find a written definition of the class in this session, so I use it as the coordinator did).

Tooling finding: this laptop has no host C++ compiler in PATH (g++/clang++/cl absent), so every host test that compiles C++ SKIPS silently under plain python (the test_board_profile_equivalence class). These host tests were run inside WSL (wsl python3, g++ there). A 'green' evaluate.py --quick on this laptop does not cover them. NOT proven: that the fix makes .76 boot (bench AC), that the 0x26/I2C/LED pins are the cause, why the eFuse says no in-package flash while the earlier estimate said FN4.

Bench result 2026-12-18 (bench-tester via coordinator): unit .76 boots beta.642 and beta.651+b5f85a9 (dev right before PR 721), but NOT 9785ad4a2 (657), dfea569 (660) and the 658 build of this lane (3f52c9a0f); no ARP, no ping, no HTTP (n=1 per build). The suspect-1 fix is therefore HYPOTHESIS NOT CONFIRMED: the regression is inside PR 721 (41a4dc825) but not (only) the pre-detection pin map.

Commit 3f52c9a0f is DISCARDED, and it is functionally wrong on a real OTGW32: in initOTDirect() the order is otdBindLinePins() (OTDirect.ino:1508), enableStepUp() (:1518), then state.hw.eMode = HW_MODE_OT_DIRECT (:1550). In auto mode comboActivePinMap() still returns the Classic map there (old auto branch), so enableStepUp() returns early (!boardProfileHas(...,BOARD_CAP_STEPUP), :1351) and the bypass relay drive is skipped (:1478): the 18V step-up and relay would not be driven on an OTGW32. The lane branch stays local and unpushed; the real fix follows the bisect inside PR 721 (candidates 13de3c231 eFuse read, d3d57a91e table, b9282c17a boardmode 4 + OT lines, 68632df2a UI, fdb7067f8, 5606f947e, 25d0e186d, d12863c02).

Bisect result (2026-12-18, bench-tester via coordinator, unit .76 = OTGW32, n=1 per build, all identified by sha256): beta.642 and 651+b5f85a9 (dev just before PR 721), 652+68632df and 654+fdb7067 BOOT; 655+5606f94 unpatched is silent (no ARP, no ping, no HTTP, no own AP). 655 with both NVS accesses removed (patch A+B, sha e5e799f8) boots; 655 with only the early open removed (patch A, sha 954b4776) boots. The merge 41a4dc825 has the same src tree as d12863c02. So the cause is the early NVS open in bootBoardModeHint() (Preferences.begin otgw-board at the top of setup(), before LittleFS and readSettings, .ino:323 of 5606f947e). The suspect-1 theory (pin map before detection) and the eFuse read at boot are NOT the cause: 654 (fdb7067) has both and boots. Mechanism of the hang is NOT known (no panic, no reset); related recorded precedent: TASK-1919 comment at LittleFS.begin(), an early flash access that hung setup() without panic.

Fix (commit fb719ff68 on lane/task-3537-fix, local, not pushed): the hint lives in an RTC_NOINIT record with a magic word (pattern of g_rtcRebootReason, ADR-239 layout kept: gate output 'RTC layout check OK: no RTC_NOINIT record in safeboot's 0x50000200-0x5000021f'). It is read at the same place as before (.ino bootBoardModeHint call, setup order unchanged), written from RAM after readSettings and from the boardmode setter. No flash access on the boot path, the otgw-board NVS namespace is gone. After a power-on the record is garbage, so a DIYLESS board runs the early Pro probe and 0x26 disarm once (the pre-TASK-3531 behaviour); warm boots skip it. Design text and the three options weighed: eFuse cannot tell DIYLESS from a Classic (both ESP32-S3FH4R2), NVS-after-readSettings keeps the flash write and no longer helps the early block.

Evidence so far: tests/test_board_hint_no_nvs_3537.py (static checks + the real hint functions compiled with a Preferences trap), red on origin/dev 9785ad4a2 (test_hint_functions_have_no_nvs FAIL, compiled part ERROR: markers absent), green on fb719ff68 (Ran 7, OK), both run in WSL; neighbours in WSL green (board_detect_persist_gate 7, board_detect_uart_lolin 5, diyless_review_fixes 18, w5500_otdirect_only_on_otgw32 6). Build fb719ff68: BUILD-EXIT 0, ino.bin 2313696 B sha256 8306af0d..., littlefs.bin sha256 89a808e6..., ledger _builds/2.0.0-beta.658+fb719ff.md. NOT verified: that .76 boots this build (bench), the mechanism of the hang, the warm-boot skip on real DIYLESS hardware, why the eFuse says no in-package flash on .76 while the earlier chip estimate said FN4. Superseded and discarded: commit 3f52c9a0f (pin-map revert) skips the step-up and relay on a real OTGW32 (OTDirect.ino:1508/1518/1550).

AC1 rewritten by the coordinator on 2026-12-18 under Robert's 17 Dec rule (inform afterwards, he can correct). Original text kept here: 'Host test models an OTGW32 module (eFuse all None, no PIC): the pin map used before detection equals the one beta.642 used; red on 9785ad4a2, green with the fix'. Reason: the bisect disproved the pin-map hypothesis (654 has that code and boots); the cause is the early NVS open. Numbering after the rewrite: old AC2 is now #1 (ticked), old AC3 (bench) is #2, old AC4 (full tests and evaluate) is #3, the rewritten AC is #4.

Rewritten AC (#4) left UNticked by otgw-dev on purpose: the host-test half is evidenced (tests/test_board_hint_no_nvs_3537.py red on 9785ad4a2, green on d122919e0, WSL, 7 tests), but the warm-boot canary half is bench-tester evidence reported through the coordinator, and bench ACs are ticked by the bench-tester from its ledger line. Tick #4 and #2 once the ledger carries the canary lines of 660+73b3d8f.

2026-12-23 bench-tester: AC2 and AC4 ticked. Ledger 2.0.0-beta.660+73b3d8f, 2026-12-18 08:42 and 08:47, raw files in bench-76 and bench-63 b660fix_73b3d8f: .76 OTA from 658+fb719ff boot 8 to 10, one /ReBoot 10 to 11, crash log empty, settings diff empty, on the network; .63 (PSRAM) OTA 15 to 17, /ReBoot 17 to 18, crash log empty, settings diff only the boardmode schema max. Warm-boot canary n=1 per unit; the host test half is the developer's record above (red 9785ad4a2, green d122919e0; src/ of d122919e0 and 73b3d8f is equal). No new run.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Pushed as d122919e0 (origin/dev), alpha zip 2.0.0-beta.660+d122919 posted. Cause (bench, n=1 each, sha256-identified): the early Preferences.begin at the top of setup() added by 5606f947e keeps an OTGW32 without PSRAM silent; removing it (patch A) or both NVS accesses (A+B) boots, the unpatched 655 does not, 642/651/652/654 boot. Fix: the board-mode hint lives in an RTC_NOINIT record with a magic word, no flash access on the boot path. Evidence per AC: AC2 ticked: DIYLESS handling untouched, host tests green in WSL (test_board_profile_diyless 8, test_otd_diyless_pinmap 7, test_diyless_review_fixes 18, test_board_detect_persist_gate 7); new tests/test_board_hint_no_nvs_3537.py red on 9785ad4a2 and green on the fix (7 tests, WSL). AC1 was written for the pin-map hypothesis that the bisect disproved (654 has that code and boots): left open, needs a maintainer decision to rewrite or waive. AC3 bench: boot canary of 660+73b3d8f passed on both bench units (OTA ok, bootcount +2, crashlog empty, settings diff empty, warm reboot up), recorded by the bench-tester in the ledger; the bench-tester ticks it, not me. AC4 open: evaluate.py --quick 107 passed 0 failed (exit code not captured); full run_tests.py NOT run (43 of 551 passed before it was stopped on the coordinator's call); targeted 27 files 26 passed, the one failure test/host/test_reboot_log_reset_raw.py MC3 fails identically on clean origin/dev (TASK-3561). NOT verified: the hang mechanism (no panic or reset; TASK-1919 is only a precedent); that the RTC hint path itself ran on a unit (TASK-3562 adds the debug line); DIYLESS hardware (warm-boot skip host-tested only); first power-on of a Classic with S3 module (cold RTC path); why the eFuse on the OTGW32 unit shows no in-package flash; the full 551-file suite. Superseded: 3f52c9a0f (pin-map revert) would skip the step-up and relay drive on a real OTGW32.

AC2 (2026-12-22): new text approved by Robert (question 26, DM 1584812436517683311). Old text: Bench (bench-tester, OTA from beta.642 on .76, settings snapshot first): the fixed build boots, gets on the network, bootcount stays.

Waiver AC2 (Robert, interactive 09:43): "A. Ja, alle drie (Recommended)" for "OTA from beta.642 on .76, bootcount stays (new text: OTA from the previous test build, boot count rises only by 2 for the update and 1 for one requested reboot)"

Evidence for AC2, build ledger 2.0.0-beta.660+73b3d8f, bench-tester, 2026-12-18: .76 updated from 658 to 660, boot count 8 to 10, settings diff empty, crash log empty; then one requested reboot, up after 21 s, boot count 10 to 11, crash log empty. n=1. The bench-tester ticks AC2. AC3 and AC4 stay open.
<!-- SECTION:FINAL_SUMMARY:END -->
