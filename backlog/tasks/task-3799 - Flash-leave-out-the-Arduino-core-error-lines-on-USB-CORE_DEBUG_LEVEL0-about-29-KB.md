---
id: TASK-3799
title: >-
  Flash: leave out the Arduino core error lines on USB (CORE_DEBUG_LEVEL=0),
  about 29 KB
status: In Progress
assignee:
  - '@claude-dev-2'
created_date: '2026-12-24T01:23:11Z'
updated_date: '2026-12-30T23:59:29Z'
field_updated_at:
  status: '2026-12-30T16:12:26.349Z'
  content: '2026-12-30T23:59:29.685Z'
labels:
  - flash-size
  - build
milestone: m-4
dependencies: []
references:
  - OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md
  - ADR-389
priority: high
ordinal: 3755000
workflow_history:
  - at: '2026-12-24T01:23:12Z'
    status: To Do
  - at: '2026-12-24T01:31:11Z'
    checked: {ac: [7]}
  - at: '2026-12-30T16:12:26Z'
    from: To Do
    status: In Progress
    checked: {ac: [11]}
  - at: '2026-12-30T17:25:27Z'
    checked: {ac: [3, 4, 10]}
  - at: '2026-12-30T17:50:41Z'
    checked: {ac: [1, 2]}
  - at: '2026-12-30T22:39:11Z'
    checked: {ac: [9]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Two of our own lines go through the same Arduino log call and would disappear too: the board detection (OTGW-firmware.ino:425) and the display found before detection (OLED.ino:567). First commit: print both with esp_rom_printf(). log_e already ends in that same ROM function (esp32-hal-uart.c:1463, ets_printf), so the route and the UART0 mute stay as they are. The comment above the first line says that it prints regardless of CORE_DEBUG_LEVEL; that is wrong and must go. Second commit: the flag. Third commit, item A16: an own __wrap_log_printf instead of the ESP Insights hook. That hook does not disappear by itself: the safeboot image is built with level 0 and still holds __wrap_log_printf (checked with nm, 2026-12-24). Source: OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md. The sizes are calculated from the 777 image, nothing was built. Not before RC2 is out. Robert, interactive in the coordinator session, read back in the transcript (2026-12-24 02:05, 2026-12-24T01:05:36Z): "Ja, weglaten (Recommended)" on CORE_DEBUG_LEVEL=0. The question said that Arduino WiFi and I2C error lines on USB go, that telnet, web page, MQTT and our own messages stay, and that we first print the board detection line ourselves. For item A16: "Ja, na RC2 in 2.0.0 (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 First commit: both own lines appear on USB with the same text as before, without the [E] prefix. Shown on a Classic with S3 module and on an OTGW32. The display line needs a board with that display fault, or a host test.
- [x] #2 No byte of these lines reaches the PIC: same check as for the UART0 mute.
- [x] #3 Size: the .ino.bin of the base commit and of this change on that same commit are built and recorded in the ledger with githash, sha256 and bytes. The difference stands next to the calculated 27,000 for the flag and 1,850 for the hook, measured apart B. When less than half of that is found, the linker map explains why before anything lands.
- [x] #4 The image holds no "[%6u][E]" text any more.
- [ ] #5 IDF error lines (esp_log) and a panic text still show on USB.
- [x] #6 docs/hardware/combo-esp32-s3-pinout.md and the manual say what USB still shows.
- [x] #7 ADR-389 is accepted by Robert before the push.
- [ ] #8 Deferred until TASK-3797 exists: the baseline of TASK-3797 is lowered in the same change (the growth limit does not exist yet; done when 3797 is built).
- [x] #9 The ledger has a soak line for the binary that lands; one soak may cover all tasks of the same train.
- [x] #10 python evaluate.py --quick shows no new FAIL and every test that names a changed file or symbol passes.
- [x] #11 evaluate.py fails on a new log_e( in src/OTGW-firmware, and is red on one that is put back.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC7: ADR-389 is accepted. Robert, interactive in the coordinator session, 2026-12-24 02:16: "ADR-387 (Recommended),ADR-388 (Recommended),ADR-389 (Recommended),ADR-390 (Recommended)". Accepted on dev since 52bbcdcb4.

Milestone from 2.0.0 to 2.0.1. Robert, interactive in the coordinator session, read back 19:20 on 2026-12-24, on the question about the savings that are not built yet: "Alleen de flashtaken". No lane or commit with code for this task was found on that day.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).

2026-12-30 16:11: moved forward as the first flash-saving task straight after the TASK-3950 bench, before other firmware lanes like 3955/3945/3948/3968: the beta.7 image is 2372128 B and check_app_size fails above 98 % = 2376335 B, so only 4207 B remain; ADR-389 gives about 29 KB. TASK-3797 (check_flash_growth, ADR-390) stays 2.1.0 unless Robert says otherwise.

2026-12-30 16:13: assignee Claude-dev-2. Dependencies 3797/3749 are no blocker: 3797 is the growth limit (does not exist yet; AC8 'lower the baseline' is adjusted or deferred until 3797 exists; AC11 evaluate-log_e-check can run); 3749 (WiFiManager debug, about 6 KB) stays separate on 2.1.0 unless Robert says otherwise. TASK-3799 may only LAND after the TASK-3950 bench step 2 on beta.10 has a PASS (otherwise the error line that TASK-3950 must prove disappears); the implementation and branch can start earlier.

2026-12-30 16:18: formal dependencies 3797/3749 removed (3797 is the growth limit that does not exist yet; AC8 deferred; 3749 stays apart on 2.1.0). TASK-3799 may only land after the TASK-3950 bench step 2 gives PASS on beta.10.

2026-12-30 17:12, Claude-dev-2, first commit (2.0.2-beta.11, lane/claude-3799, on top of the TASK-3950 commit). The board detection line and the display line use esp_rom_printf(), with the line end in the text because log_e() added it. The wrong comment about CORE_DEBUG_LEVEL is gone. tests/test_own_usb_lines_3799.py cuts both real pieces of code out and compiles them with log_e() as the empty macro of level 0: the old code printed nothing (red), the new code prints the exact text without [E] (7 tests OK).

AC11: evaluate.py has the check 'No Arduino core log calls'. It also refuses ESP_LOGx in .ino, .cpp and .h files, because the Arduino core maps those to log_e() there (CONFIG_ARDUHAL_ESP_LOG=1). Red with log_e() put back in OLED.ino (rc 1, Failed 1), green without it (116 passed, 0 failed).

AC2, read in the code and the image, not on a unit: esp_rom_printf and ets_printf, where log_e() ends, are the same ROM address 0x400005d0 (nm on the .elf of beta.7), so platformMuteUart0Console() covers the new call as well. Robert chose today (Q5, option B, passed on by the coordinator) that the flag and the hook both go into 2.0.2. Next step: the flag, then the hook (beta.12); the builds wait for the PASS of bench step 2 of TASK-3950.

2026-12-30 17:14, Claude-dev-2, second commit (still 2.0.2-beta.11, only platformio.ini changes the image). env esp32-combo gets -DCORE_DEBUG_LEVEL=0; until now the core took level 1 from its sdkconfig. Read in the core and in NimBLE: going from level 1 to 0 only takes text away, no other code depends on it. The image of beta.7 has 284 texts of the form [%6u][E], 16610 B; the code around the calls comes on top. A test checks that the normal image has the flag once (red without it).

AC6, half: docs/hardware/combo-esp32-s3-pinout.md says what USB still shows, taken from the code. The manual follows through Claude-docs. AC5 is still open: an error line of the ESP-IDF and a crash text have to be seen on a unit.

AC3, measured 2026-12-30. Base 2.0.2-beta.10+025e373: .ino.bin 2372224 B, sha256 93dfeb44... With the flag, on that same commit, 2.0.2-beta.11+13bb59f: 2321984 B, sha256 90a03869... That is 50240 B less; calculated was 27000 B. Linker maps: .flash.text -26976 B, .flash.rodata -23256 B. Only error lines of the Arduino core are gone, with their texts, file names, function names and code. The hook (calculated 1850 B) leaves by itself with the flag: __wrap_log_printf and esp_diag are not in the elf, so it cannot be measured apart. Robert, DM 1587883635376263340 (Q8 = A, passed on by OMP-Coordinator): beta.12 with our own hook is dropped, ADR-389 gets a dated correction. Maps and files: OTGW-field-data/size-3799.

AC4: 284 texts [%6u][E] in beta.10, 0 in beta.11. AC10, on 13bb59f34: evaluate.py --quick 117 passed, 0 failed; run_tests -j 2 on the tests that name a changed file: 104 files, 104 passed, 0 failed, 4 single tests skipped by themselves; test_diyless_review_fixes 18 OK, run apart on 95f7281a4 (same code plus the dropped hook).

Bench .76 (OTGW32) on beta.11, 18:00: 0 error lines of the Arduino core (12 on beta.10), the detect line once, whole and equal to beta.10, five ESP-IDF error lines, settings 0 differences, MQTT and health good. The sixth ESP-IDF line (esp_eth) is still in the image; it is exactly 64 bytes when the start takes 10 s or more and then waits in the USB driver of the PC for more output. That is an older gap in platformUsbJtagPutc, not this change; see the ledger of beta.11. Open: AC1 and AC2 on .63 (Original OTGW with PIC), AC5 the crash text, AC6 the manual (lane/claude-docs-3799 9d00c2f6a), AC9 the soak.

2026-12-30 17:30: AC6 ticked: the hardware page and the manual now say what USB shows (lane/claude-docs-3799 9d00c2f6a, landed 010be1216). The ADR-389 correction (0ed29434a) was already landed as 3da7322ba; bde94ef99 had no remaining diff after rebase (its task-file text was already on dev).

AC1, .63 (Original OTGW with S3 module), bench 2026-12-30 18:36 to 18:41, raw logs read by Claude-dev-2 (OTGW-field-data/bench-202-beta.11/c63/). beta.10: 10 core error lines in 60 s, the detect line with the prefix '[  1536][E][OTGW-firmware.ino:427] resolveHardwareMode():'. beta.11: 0 core error lines, the detect line once, whole, on its own line, no prefix, same values. With .76 (OTGW32) at 18:00 both boards are shown; the display line has its host test, as the criterion allows.

AC2, .63 on beta.11: PIC found at that start (picEnabled=1), version 6.8, pic16f1847 and type gateway unchanged, settings equal, 0 error answers of the PIC in the telnet log. Limit: telnet connected 5 s after the detect line (18:40:02 against 18:40:07), so an answer to that one line would not be in the log. The code covers that part: platformMuteUart0Console() sets ROM output channel 1 (UART0) to a function that prints nothing and channel 2 to USB, and esp_rom_printf() has no other way out.

One ESP-IDF line on .63, 'E (5501) task_wdt: esp_task_wdt_reset(707): task not found', is not new: 3 of 5 starts of .63 on 2.0.0-beta.999 had it on 26 December (bench-63/3745). It comes when initWatchDog() takes the idle task of core 0 off the watchdog (task_wdt.c:273 of ESP-IDF 9bb7aa84fe) while that task reports. That it was that task in this start is inferred, not measured. No effect; nothing changed.

AC5 half shown: ESP-IDF lines still appear (.76 five, .63 one). The text of a crash was not tested, so AC5 stays open. AC9 waits for the soak of the final 2.0.2 build. Dropped: the third commit with a hook of our own (Robert, Q8 = A).

2026-12-30 23:39 Claude-dev-2, AC9. The binary that landed is v2.0.2, build 2.0.2+0e8b78d (.ino.bin sha256 eeffccb1..., CORE_DEBUG_LEVEL=0 in platformio.ini). Its soak line is in OTGW-field-data/_builds/2.0.2+0e8b78d.md: 75.1 minutes on .63 and .76, 299 of 299 samples good per unit, no restart, MQTT connected in every sample. The raw samples were read and calculated again by Claude-dev-2. One soak covers all tasks of 2.0.2.
Still open: AC5, the text of a crash on USB was not tested (ESP-IDF error lines were seen on both units with beta.11). AC8 waits for TASK-3797.

2026-12-31 00:42 AC handover (Claude-dev-2 -> coordinator): AC5 -> OMP-bench-tester; AC8 -> Claude-dev in connection with TASK-3797.

2026-12-31 00:56, Claude-dev-2, details of the handover of #5: the release image has no way to cause a crash that I could find in src/OTGW-firmware. Proposed route, as in TASK-1479: a local test build on v2.0.2 with the same build flags (CORE_DEBUG_LEVEL=0) and a telnet key that calls abort(), never committed, pressed after more than 60 s of normal running. It needs a build slot. PASS: the USB recording (scripts/capture-serial.py) shows "abort() was called" or "Guru Meditation", a Backtrace line and "Rebooting...". After the test 2.0.2+0e8b78d goes back on the unit. The first half of #5 was seen on 2.0.2-beta.11: ESP-IDF error lines on USB on both units.
<!-- SECTION:NOTES:END -->
