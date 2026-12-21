---
id: TASK-3523
title: >-
  DIYLESS U2: board-profile table in boards.h for the existing three maps,
  accessors read it, no behaviour change
status: Done
assignee:
  - '@claude'
created_date: '2026-12-17T21:53:40Z'
updated_date: '2026-12-21T13:00:59Z'
labels:
  - combo
  - hardware
milestone: 2.0.0
dependencies:
  - TASK-3530
priority: high
ordinal: 1446000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-354 option C. Move pins, capability bits (step-up, relay, W5500, status pixel, PIC watchdog), slug and name per board into one const table in the Platform library; active*(), boardPinReserved(), boardHasOutputPin(), hardwareTypeName() read the active profile. OTGW32 and Classic behaviour unchanged.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Bench regression on OTGW32 and Classic: same detection log lines, device/info identical except build id; evaluate.py --quick no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Implemented (beta.649): boards.h BOARD_CAP_* bits, struct BoardProfile and kBoardProfiles[4] (OTGW32, Classic S3 Mini, Classic Pro, DIYLESS row not yet selectable), boardProfileAt/Has/Reserves; fixed boards get BOARD_FIXED_CAPS. OTGW-firmware.h: COMBO_MAP_DIYLESS_S3MINI = 3, comboActivePinMap case 4 (unreachable: settings still clamp boardmode to 0-3), activeI2c*/Button/Led1/Led2, boardPinReserved and boardHasOutputPin read the table. OTDirect.ino: enableStepUp, the relay drive and bStepUpEnabled gated on the profile caps. picRstPinFor unchanged. Tests: test_board_profile_diyless 8/8 green; 16 board/pin/relay test files green; test_board_pin_reserved mutant now mutates the Pro row of a boards.h copy; test_otd_relay_boot_drive prelude stubs the cap check. evaluate.py --quick: 113 checks, 0 failed, 1 warning (same as before). Open for TASK-3524: legacyPinMigrated treats the DIYLESS map as OTGW32; LED and I2C pins -1 on the DIYLESS row must be handled by the LED driver, Wire.begin and OLED before boardmode 4 becomes selectable.

2026-12-17 22:15 UTC: esp32-combo build of d3d57a9 NOT verified. ./build.sh stops at the safeboot step: the pioarduino penv setup downloads platformio-core v6.1.18 from a GitHub archive URL, and the cloud session's proxy answers 403 (GitHub access is scoped to this repo). Putting PyPI platformio 6.1.18 into the penv did not fix it. Pushed to claude/modest-ramanujan-njefug as unbuilt; it needs a build.bat build on the laptop and a bench regression run (OTGW32 + Classic) by the bench-tester before any merge to dev.

2026-12-17 22:28 UTC: cloud build fixed (environment only: PyPI platformio 6.1.18 in the penv, proxy CA appended to the penv certifi bundle; buglog bug-237). ./build.sh exit 0 for 2.0.0-beta.649+df04f34 (code identical to d3d57a9 plus notes): esp32-combo app 2309763 of 2424832 B (95.3%), RAM 146044 B (44.6%); safeboot 931231 of 983040 B (94.7%). Artifact /home/user/OTGW-build-archive/2.0.0-beta.649+df04f34.zip (cloud container, not reachable from the bench laptop: the bench-tester rebuilds the same githash with build.bat). Still open: bench regression OTGW32 + Classic.

2026-12-17: after the merge with dev, our TASK-3520/3521/3522 are renumbered to TASK-3528/3529/3530 and ADR-354 (DIYLESS) to ADR-357; dev created its own TASK-3520..3522 and ADR-354..356. Earlier text and commits in this task use the old ids.

2026-12-18 host evidence (equivalence): tests/test_board_profile_equivalence.py cuts activeI2cSda/Scl, activeButton, activeLed1/2, boardHasOutputPin and the [board-pin-reserved] block from the real OTGW-firmware.h and compiles them with the real combo boards.h. Golden data = output of the same harness on the pre-table code 2f0050c (parent of d3d57a9). Result: OK on current code, OK on 2f0050c (OTGW_FIRMWARE_H/OTGW_BOARDS_H pointed at the old copies), FAIL on a mutation (PIN_CLASSIC_PRO_LED2 41->42: map 2 led 14/42 != 14/41). So maps 0-2 (OTGW32, Classic S3 Mini, Classic Pro) keep identical I2C, button, LED, output and reserved pins (GPIO 0..48). Not covered: real pin drive on hardware; AC#1 (bench regression OTGW32 + Classic) stays open, requested from the coordinator.

Code landed bc6e99543 on origin/dev, only bench/field AC open, moved per Robert rule 17 Dec (coordinator approved 2026-12-19).

Code landed bc6e99543 on origin/dev, only bench/field AC open, moved per Robert rule 17 Dec (coordinator approved 2026-12-19).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-21 by otgw-docs on the coordinator's order, under Robert, 2026-12-17 09:37 (CLI, verbatim): "als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel." and "Bench test = Host test." His hard stop (09:38): "harde stop is al er geen groen / rood test zijn die een fix of change of code aantonen." Code: d3d57a91e (test bc6e99543) is an ancestor of the public tag v2.0.0-beta.694 (git merge-base --is-ancestor, checked 2026-12-21). Red/green: tests/test_board_profile_equivalence.py, OK on the fix and on the pre-table code 2f0050c (golden equivalence), FAIL on a mutation PIN_CLASSIC_PRO_LED2 41->42 (task notes). The earlier ACs were ticked with the evidence in the notes. Open AC met by the rule (bench test = host test, field = the public beta): #1 Bench regression on OTGW32 and Classic: same detection log lines, device/info identical except build id. Not verified: this AC on a real unit; no bench run and no field report was read for this close. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
