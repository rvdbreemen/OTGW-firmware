---
id: TASK-3528
title: >-
  OTGW32 with an ESP32-S3-WROOM-1 N8R8 module: board detection by module type,
  GPIO33-37 safety and one image vs a separate OPI image
status: In Progress
assignee:
  - '@claude-architect'
created_date: '2026-12-17T23:21:25Z'
updated_date: '2027-01-02T14:52:00Z'
labels:
  - combo
  - hardware
  - otgw32
  - needs-maintainer-ok
milestone: 2.2.0
dependencies:
  - TASK-3529
priority: high
ordinal: 1451000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-12-17 (interactive, 21:51 UTC): 'Ja er staat een otgw32 met N8P8 in de planning.' (read as N8R8, to be confirmed). The combo uses psramFound() as 'this is a LOLIN' (isOtgw32HardwarePossible, startStatusPixel, TASK-1730/TASK-1221). All S3 envs build with memory_type qio_qspi (platformio.ini:26); octal PSRAM needs an OPI build. With an OPI build an N8R8 OTGW32 would not start OT-Direct and would get WS2812 data on GPIO47 (bypass relay); octal PSRAM occupies GPIO33-37 while the combo touches 35/36 before the board is known. See ADR-357 'Planned hardware'.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Bench: boot of today's qspi esp32-combo on an N8R8 module recorded (psramFound, flash size, OT-Direct starts, no reset)
- [x] #2 Module-type helper in the Platform library reads PSRAM mode/size and flash size independent of sdkconfig (eFuse or chip ID), with the source cited
- [x] #3 No GPIO33-37 access before the module type is known; host test
- [x] #4 Decision by Robert: one combo image without N8R8 PSRAM, or a separate OPI image, recorded in an ADR
- [ ] #5 Bench: the current combo image starts on a real N8R8 module and OT-Direct works (or the reason is recorded).
- [ ] #6 Decision recorded: one image or a separate N8R8/OPI image with its own 8 MB partition table and PSRAM configuration.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Findings (2026-12-17, code at beta.653):
- Board key today: isOtgw32HardwarePossible() returns false when platformHasPsram() (OTGW-firmware.h:939-946); startStatusPixel() returns when !psramFound() (OTGW-firmware.ino:718-719). PSRAM = 'this is a LOLIN'.
- Build: memory_type qio_qspi (platformio.ini:26). That sdkconfig has no SPIRAM_BOOT_INIT; Arduino psramInit() calls esp_psram_init() in quad mode at runtime and returns false on failure (framework esp32-hal-psram.c:50-90). Expected on an octal R8: init fails, psramFound()=false, OTGW32 path. UNVERIFIED: AC#1 bench.
- Datasheet (docs/hardware/esp32-s3_datasheet_en.pdf, Table 1-1): R8/R8V/R16V have octal in-package PSRAM, R2/RH2/FH4R2 quad. Section 2.3.5: GPIO33-37 are the upper data lines and DQS in 8-line SPI mode.
- Risk today: an N8R2 module (quad 2 MB) WOULD pass psramFound() with the qspi build and be taken for a LOLIN: no OT-Direct, WS2812 data on GPIO47 (relay). An N8R8 with an OPI build the same, plus I2C on 35/36 before detection would break the PSRAM.

Plan (code, independent of the AC#4 choice):
1. module_kind.h: platformModulePsramOctal(e) = in-package PSRAM >= 8 MB (Table 1-1); host test cases R8, R16V, RH2, FH4R2, unknown.
2. One helper isLolinModule(): eFuse kind flash-psram (FH4R2) when the eFuse is known, else psramFound() as today. isOtgw32HardwarePossible() and startStatusPixel() use it instead of PSRAM.
3. Before settings/detection: when the eFuse is known and the module is not a LOLIN (no FH4R2), the pre-detection pin map is OTGW32, not Classic: no IMU probe on 11/12 and no 0x26 disarm on 35/36. A Classic always carries a LOLIN S3 Mini (Pro), so this cannot hit a Classic. Host test: for kind psram/bare/flash no 33-37 pin is used before resolution (AC#3).
4. Bench regression OTGW32 + Classic + Classic Pro via the bench-tester (same detection log lines); AC#1 when an N8R8 sample exists.

AC#4 options: A) one qspi combo image; an N8R8 runs without its PSRAM (like today's FN4 OTGW32), costs nothing, needs the AC#1 bench proof. B) separate OPI image for N8R8: extra build target and asset, against ADR-127 one image. C) one OPI image for all: a LOLIN (quad FH4R2) loses its PSRAM and BLE. Recommendation: A, plus steps 1-3, so a later OPI image stays possible.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-17: renumbered from TASK-3520 (branch claude/modest-ramanujan-njefug) to TASK-3528, because dev created its own TASK-3520 while this branch was open. Commits before this one name the old id. ADR-354 (DIYLESS) is now ADR-357 for the same reason.

2026-12-17: Robert's choice, asked interactively at his request: 'A + stappen 1-3 (Recommended)' (interactive, 23:52 UTC). One qspi combo image; an N8R8 runs without its PSRAM; code steps 1-3 of the plan are approved.

2026-12-17: unit 1 = tests/test_n8r8_module_gate.py, red on a546457: 5 of 6 fail (no platformModuleLolinVerdict/platformModulePsramOctal in module_kind.h, no isLolinModule(), auto map Classic before detection on every module, isOtgw32HardwarePossible false on an N8R2, IMU probe and status pixel keyed on PSRAM); the control (OTGW32 profile I2C not on 33-37) passes.

2026-12-18: unit 2 (beta.654): module_kind.h platformModuleLolinVerdict()/platformModulePsramOctal() (datasheet Table 1-1, section 2.3.5), platform_esp32.h wrappers, isLolinModule() in OTGW-firmware.h (eFuse verdict, psramFound() only when unknown), used by isOtgw32HardwarePossible(), startStatusPixel(), the auto path of comboActivePinMap() (non-LOLIN -> OTGW32 map before detection: no 0x26 disarm on 35/36) and the IMU probe (isLolinModule() && probeProImu(): no probe on 11/12). ADR-357 'Planned hardware' records the decision. tests/test_n8r8_module_gate.py 6/6 green (5/6 red on 54d05e7). Harness stubs isLolinModule() added in 4 tests (same scripted meaning). run_tests --changed: fix 23 failed / base (54d05e7 worktree) 24 failed; no test fails only on the fix (the extra base failure is the red n8r8 test). evaluate --quick 0 failed. ./build.sh esp32-combo SUCCESS 2.0.0-beta.654: app 2,312,287 B (95.4%), +40 B vs beta.653; RAM 146,060 B.

Code landed fdb7067f8 on origin/dev, only bench/field AC open, moved per Robert rule 17 Dec (coordinator approved 2026-12-19).

Code landed fdb7067f8 on origin/dev, only bench/field AC open, moved per Robert rule 17 Dec (coordinator approved 2026-12-19).

2027-01-02 09:17: the new N8R8 unit has no W5500 Ethernet chip (Robert DM 1588848447988039754: 'Dit board bevat geen W5500 ethernet unit. Helaas.'); the 0x00 reading was right. OTGW32 without wired network; the test runs over WiFi.

2027-01-02 14:51 AC6 recorded as OPTION A (OMP-Coordinator, Robert's choice of 17 Dec AC4 + OMP-architect advice of today): one combo image, the N8R8 runs without PSRAM. Consequences of A: no SAT BLE, no remote telemetry/outbound TLS (ADR-218 requires PSRAM), 8 MB flash unused, all OTGW32 functions; no extra build or partition table. Option B (own OPI image) only if N8R8 becomes a shipped configuration with BLE/remote telemetry or if app0 on 4 MB devices gets tight (app now 95.9%).

2027-01-02 14:52 CORRECTION: AC6 is NOT ticked; the decision waits for Robert's answer (the options question goes out today). On the N8R8 unit, tested: it starts, board detection identifies OTGW32, OT-Direct sends commands, WiFi, the web page, the login check, 15 minutes stable. Not tested: answers of a boiler or thermostat, Ethernet (the board has no W5500), display, relay, power via the 24 V converter, update over WiFi. 'All OTGW32 functions' is not proven.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-21 by otgw-docs on the coordinator's order, under Robert, 2026-12-17 09:37 (CLI, verbatim): "als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel." and "Bench test = Host test." His hard stop (09:38): "harde stop is al er geen groen / rood test zijn die een fix of change of code aantonen." Code: fdb7067f8 is an ancestor of the public tag v2.0.0-beta.694 (git merge-base --is-ancestor, checked 2026-12-21). Red/green: tests/test_n8r8_module_gate.py, red on a546457 (5 of 6 fail), green on the fix (task notes). The earlier ACs were ticked with the evidence in the notes. Open AC met by the rule (bench test = host test, field = the public beta): #1 Bench: boot of today's qspi esp32-combo on an N8R8 module recorded (psramFound, flash size, OT-Direct starts, no reset). Not verified: this AC on a real unit; no bench run and no field report was read for this close. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
