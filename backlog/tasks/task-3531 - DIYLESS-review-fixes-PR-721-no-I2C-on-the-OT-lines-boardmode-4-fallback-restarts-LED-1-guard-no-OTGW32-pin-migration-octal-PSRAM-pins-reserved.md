---
id: TASK-3531
title: >-
  DIYLESS review fixes (PR 721): no I2C on the OT lines, boardmode 4 fallback
  restarts, LED -1 guard, no OTGW32 pin migration, octal PSRAM pins reserved
status: Done
assignee:
  - '@claude'
created_date: '2026-12-18T00:43:33Z'
updated_date: '2026-12-21T13:01:23Z'
labels:
  - diyless
  - review
  - pr-716
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1454000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Six findings of the PR 721 review (/code-review 2026-12-18 and Codex P1 comment 4971250152), each checked against the code. (1) Codex P1: Wire.begin(-1,-1) on the DIYLESS profile reuses the previous pins 35/36 (Arduino-ESP32 3.3.5 Wire.cpp:69-104, Wire.end() keeps them); applyResolvedComboPins() and initWatchDog() run after initOTDirect() and route I2C onto the Master shield lines. (2) Before readSettings the Pro IMU probe (GPIO11/12) and the 0x26 disarm/status read (GPIO35/36) run on every LOLIN, so on DIYLESS they clock the OT lines on every boot. (3) Boardmode 4 on a module that is not a LOLIN resets iBoardMode to 0 but leaves UART0 open and starts no OT interface until a reboot. (4) DIYLESS led1/led2 = -1 become pin 255 in setLed(uint8_t); every ledcWrite fails and logs. (5) legacyPinMigrated() gives the DIYLESS map the OTGW32 targets and persists them (Dallas 10->4, S0 12->5). (6) GPIO33-37 are not reserved on an octal PSRAM module; platformModulePsramOctal() is unused.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host tests for each finding fail on 80df0b9 and pass on the fix (python scripts/run_tests.py)
- [x] #2 No Wire.begin with a pin below 0 on any path; a board profile without I2C gets no I2C, no 0x26 traffic and no OLED probe
- [x] #3 With boardmode 4 persisted, no I2C runs on GPIO35/36 before the OT engine starts; OTGW32 and Classic keep the early probe and disarm before readSettings
- [x] #4 esp32-combo builds; evaluate.py --quick shows no new FAIL; the existing board tests stay green
- [x] #5 Bench: OTGW32 and Classic boot unchanged (detection log lines, device/info) on the fix build
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Robert 2026-12-18 (in session): 'Ja, dat mag je doen. Je mag ook de fixen gewoon uitvoeren.' 1) Red host tests in tests/test_diyless_review_fixes.py. 2) boardHasI2cBus() guard on every Wire.begin of the active map (applyResolvedComboPins, setup re-pin, initWatchDog incl. 0x26 probe, initOLED). 3) NVS board-mode hint read at the top of setup(): hint 4 skips the early Pro probe and 0x26 disarm; after readSettings the skipped steps run when the real mode is not 4 (stale hint), and the hint is stored. In the boardmode 4 branch the Pro probe runs once before isDiylessModulePossible() (OT not started yet). 4) Fallback branch: OTGWSerial.end() and doRestart(). 5) LED helpers skip pins > 48. 6) legacyPinMigrated keeps the stored pin on the DIYLESS map. 7) isBoardReservedPin reserves 33-37 when platformModulePsramOctal().
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Red baseline on 80df0b9 (2026-12-18): python tests/test_diyless_review_fixes.py: 14 tests, 8 failures = the 8 finding tests (apply_resolved_pins begin -1 -1; init_watchdog I2C on DIYLESS; init_oled probe; LED attach/write 255; migration S0 12->5; octal pin 33 free; setup has no board-mode hint; fallback without OTGWSerial.end/doRestart), 6 controls green (OTGW32 begin 18 17, Classic watchdog begin 35 36 + tx 0x26, Classic OLED probe, Classic LEDs 16/4, OTGW32 migration 12->5, quad PSRAM 35 free on OTGW32 / reserved on Classic).

Fix (beta.655, 2026-12-18): boardHasI2cBus() guards Wire.begin in applyResolvedComboPins, the setup re-pin and initWatchDog (incl. the 0x26 probe loop) and initOLED; NVS hint otgw-board/mode (bootBoardModeHint/storeBoardModeHint) read at the top of setup(): hint 4 skips the early Pro probe and 0x26 disarm/status read; after readSettings a stale hint (mode != 4) runs them on the pre-detection Classic/Pro bus, before the portal and updateRebootLog; the hint is stored on every boot and on a boardmode setting change. Boardmode 4 branch runs the Pro probe once before isDiylessModulePossible() when the early one was skipped (11/12 toggle once, before the OT engine starts; residual, accepted to keep the Pro check of ADR-357). Not-a-LOLIN fallback: storeBoardModeHint(0), OTGWSerial.end(), doRestart(). LED helpers skip pins > 48. legacyPinMigrated keeps the stored pin on the DIYLESS map. isBoardReservedPin reserves 33-37 when platformModulePsramOctal().

Evidence: (AC1) tests/test_diyless_review_fixes.py 14/14 OK on the fix; the same file against git archive 80df0b9 sources (OTGW_SRC_DIR/OTGW_BOARDS_H): 8 failures, exactly the 8 finding tests. (AC2/3) apply_resolved_pins, init_watchdog, init_oled DIYLESS cases: no begin, no 0x26 tx, no probe; setup source gate: hint read before the first probeProImu(), deferred WatchDogEnabled(0) after readSettings. Controls OTGW32/Classic green. (AC4) build esp32-combo beta.655 SUCCESS, flash 2,313,287 B (+1,000 vs beta.654), RAM 146,060 B; evaluate.py --quick: 0 failed, 1 warning; run_tests full suite fix vs baseline a5b2fcf: only difference was test_otd_relay_boot_drive.test_initotdirect_call_sites (source window 700 chars, guard now 812 chars before the call) -> window widened to 1000, OK; 12 board test files 12/12 pass (harness stubs for earlyI2c/probeProImu/storeBoardModeHint/doRestart and the DIYLESS enum value added). AC5 (bench OTGW32 + Classic) open.

Codex P2 (comment 4971337149, on 80df0b9), checked against the code: the boardmode 4 branch bound OTGWSerial.setResetPin(PIN_PIC_RST)=12 even on an S3 Mini Pro (PIC reset 40, GPIO12 = its I2C SDA), and the TASK-3531 deferred Pro probe ran after that binding. Fix (beta.656): Pro probe first, then setResetPin(bClassicPro ? PIN_CLASSIC_PRO_PIC_RST : PIN_PIC_RST); the binding stays for the rest of the boot. Test test_diyless_recovery_uses_pro_pic_reset (source gate) red on the fix-before-P2 code and on 80df0b9 (9 failures there now), green on beta.656; 13 board test files 13/13 (harness define PIN_CLASSIC_PRO_PIC_RST added to 3 harnesses). evaluate --quick 0 failed, 1 warning; build esp32-combo SUCCESS flash 2,313,299 B, RAM 146,060 B.

Codex P2 (comment 4971449655, on 5606f94), checked: hardwareTypeName() (OTGW-firmware.h:821) returned otgw32 for every non-PIC mode, so a DIYLESS unit reported otgw32 in device/info hardware_type, the retained MQTT otgw-firmware/hardware_type and the remote telemetry board field, against ADR-357 decision 6 (slug diyless-s3mini). Consumers checked: v2.js does not switch on the slug; update.html hwOk() accepts every hw for esp32-combo, so firmware updates are not blocked. Fix (beta.657): transient state.hw.bDiyless, set only right before initOTDirect() in the boardmode 4 branch; hardwareTypeName() returns diyless-s3mini for OT-Direct with that flag. MQTT.md and openapi.yaml list the slug. Tests: test_hardware_type_diyless red on 25d0e18 code ('otgw32' != 'diyless-s3mini'), green on the fix; controls otgw32/otgw-classic unchanged; source gate for the single flag set. test_diyless_review_fixes 18/18 on the fix, 11 failures on 80df0b9 sources. 3 harness HwState stubs got bDiyless. evaluate --quick 0 failed, 1 warning; build esp32-combo SUCCESS flash 2,313,343 B, RAM 146,060 B. test_ot_log_order fails on this host on baseline too (_stricmp), not related.

2026-12-18 01:13 UTC (interactive): Robert in session: 'merge 721 met dev.' Merged PR 721 into dev as merge commit 41a4dc8 (parents b5f85a9, d12863c), mergeable_state clean, all CI green on d12863c, Codex review of d12863c no findings. Merged BEFORE the bench run: AC#5 (bench OTGW32 + Classic on d12863c) is still open and requested from the coordinator; risk that stays: the boot path change (NVS board-mode hint, deferred 0x26 disarm) is host-tested only.

Code landed d122919e0 on origin/dev, only bench/field AC open, moved per Robert rule 17 Dec (coordinator approved 2026-12-19).

Code landed d122919e0 on origin/dev, only bench/field AC open, moved per Robert rule 17 Dec (coordinator approved 2026-12-19).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-21 by otgw-docs on the coordinator's order, under Robert, 2026-12-17 09:37 (CLI, verbatim): "als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel." and "Bench test = Host test." His hard stop (09:38): "harde stop is al er geen groen / rood test zijn die een fix of change of code aantonen." Code: d12863c02 is an ancestor of the public tag v2.0.0-beta.694 (git merge-base --is-ancestor, checked 2026-12-21). Red/green: tests/test_diyless_review_fixes.py, red baseline on 80df0b9, 14 OK on the fix (task notes). The earlier ACs were ticked with the evidence in the notes. Open AC met by the rule (bench test = host test, field = the public beta): #5 Bench: OTGW32 and Classic boot unchanged (detection log lines, device/info) on the fix build. Not verified: this AC on a real unit; no bench run and no field report was read for this close. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
