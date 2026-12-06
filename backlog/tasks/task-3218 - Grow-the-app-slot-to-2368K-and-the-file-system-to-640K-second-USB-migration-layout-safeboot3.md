---
id: TASK-3218
title: >-
  Grow the app slot to 2368K and the file system to 640K (second USB migration,
  layout safeboot3)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-03T12:08:00Z'
updated_date: '2026-12-06T22:25:07Z'
labels:
  - firmware
  - partition
milestone: 2.0.0
dependencies: []
ordinal: 1224000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert chose option 1 of the flash-room report (DM 1578018197066481676, B) and rebuild-with-new-layout before the beta (DM 1578018406031032405, B). Table: app0 0x100000/0x250000 (2368K), spiffs 0x350000/0xA0000 (640K), coredump unchanged. New layout word safeboot3; safeboot2 (2304K/704K, two bench units) stays recognised as an old layout that needs --migrate. Amends ADR-298 and ADR-191 (ADR via otgw-architect).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Partition CSV and every mirror carry the new numbers (tests/test_partition_mirrors.py green)
- [x] #2 A unit on safeboot, safeboot2 or legacy is refused over OTA and by the flash tools with a --migrate hint (host tests red then green)
- [x] #3 check_app_size gate and build.py LittleFS budget use 2368K/640K; build passes the 98 percent gate
- [x] #4 evaluate.py --quick shows no new FAIL
- [x] #5 Bench: USB --migrate from beta.521 layout on .63 and .76, settings kept, OTA after (bench-tester)
- [x] #6 Bench: a unit on the beta.504 release image (v2.0.0-beta.504 assets flashed by USB first, safeboot table) is migrated with flash_otgw --migrate to safeboot3, settings kept, OTA works afterwards (bench-tester; gates the beta publish)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan 13:25: new table app0 0x100000/0x250000 (2368K), spiffs 0x350000/0xA0000 (640K), layout word safeboot3; safeboot2 and safeboot stay recognised as old layouts needing --migrate (flash_otgw.sh/.bat, ota_flash.py, update.html). Mirrors per tests/test_partition_mirrors.py. LittleFS budget 580 KiB <= 640K. ADR-316 (Proposed, otgw-architect). Public path is beta.504 safeboot -> safeboot3 in one migration; safeboot2 was never published (2 bench units only).

2026-12-05 07:3x otgw-architect, AC2 red half (coordinator order 07:31): worktree detached at 12939242d^ = ac3de5414, the test files of 12939242d checked in on top (git checkout 12939242d -- tests/test_partition_mirrors.py tests/test_build_safeboot.py tests/test_flash_otgw_bat_layout.py tests/test_flash_otgw_sh_update.py tests/test_ota_flash.py tests/test_firmware_ota_path.py tests/test_app_size_check.py tests/test_app_size_combo_temp_limit.py tests/webui/update-orchestrator.test.mjs), each run with python tests/<t>.py. RED: test_partition_mirrors 'Ran 8 ... FAILED (failures=2)'; test_build_safeboot 'Ran 11 ... FAILED (failures=1)'; test_flash_otgw_bat_layout 'Ran 3 ... FAILED (failures=2)' ('unknown(app0=0x250000)' != 'safeboot3'); test_flash_otgw_sh_update 'Ran 11 ... FAILED (failures=6)', among them test_new_images_on_a_unit_with_the_2304k_table_are_refused_before_any_write: ''--migrate' not found'; test_firmware_ota_path 'Ran 15 ... FAILED (failures=1)' ('unknown' != 'safeboot3'); test_app_size_check 'Ran 8 ... FAILED (failures=1)'; test_ota_flash 'Ran 34 ... OK'; test_app_size_combo_temp_limit 'Ran 6 ... OK'; node --test tests/webui/update-orchestrator.test.mjs: pass 50, fail 0, skipped 11.

2026-12-05 07:3x otgw-architect, GREEN on origin/dev 91531a831 (same commands): test_partition_mirrors 8 OK, test_build_safeboot 11 OK, test_flash_otgw_bat_layout 5 OK, test_flash_otgw_sh_update 11 OK, test_ota_flash 49 OK, test_firmware_ota_path 15 OK, test_app_size_check 8 OK, test_app_size_combo_temp_limit 6 OK; update-orchestrator.test.mjs pass 50, fail 0, skipped 11 (run earlier the same morning on 91531a831). Gap: the OTA side (scripts/ota_flash.py, the update page) does not go red, because the code before the change already refused ANY different otgw-layout word (generic [a-z0-9]+ comparison, ADR-316 Context); its refusal is generic and pre-existing. Red then green is shown for the flash tools (flash_otgw.sh/.bat) and the firmware layout detection (partitionLayoutFor, OTGW-ModUpdateServer-esp32.h:133-139).

2026-12-05 07:3x otgw-architect, AC3 and AC4: no build of my own ran. AC3 from existing build logs (coordinator 07:36 accepts these for 'build passes'): OTGW-field-data/_builds/beta.558+23d7cb5/build_release558.log:240 and _builds/beta.563+81e62f1/build_7.log:240 both say 'LittleFS budget OK: 536 KiB assets + 96 KiB reserve <= 640 KiB partition'; .ino.bin 2,287,280 B (558) and 2,287,952 B (563) = 94.3 % and 94.4 % of the 2368K slot (2,424,832 B), under the 98 % gate; ledgers for beta.535 to beta.539 show 94.20 to 94.29 % of the app slot; the gate code itself is red then green above (test_app_size_check). AC4: python evaluate.py --quick on origin/dev 91531a831, exit 0, 'Total Checks: 111 / Passed: 104 / Warnings: 0 / Failed: 0 / Info: 7 / Health Score: 100.0%'; full output OTGW-field-data/_comms/task3218_evaluate_quick_91531a831_2026-12-05.txt.

2026-12-05 otgw-architect, LittleFS margin: builds 558 and 563 (log line 240 in both) leave 640 - (536 + 96) = 8 KiB, not the 60 KiB ADR-316 states (it counted 484 KiB of assets). A few KiB of web asset growth now fails the build through littlefs_budget_error (build.py:1025-1034). Put to Robert in the stable triage by the coordinator. AC5 and AC6 stay open: the bench runs exist (bench-76/2026-12-03_layout_migration_12779e4, bench-63/2026-12-03_layout_migration/retest) but have no ledger line yet; see OTGW-field-data/_comms/adr316_3218_readiness_2026-12-05.md.

2026-12-05 09:5x bench-tester: AC5 evidence. .76: USB --migrate beta.521+4bf290c (partition_layout safeboot2) -> 522+12779e4 (safeboot3) 2026-12-03 16:12, 'Settings restored and verified', settings.ini 0 differing lines (bench-76/2026-12-03_layout_migration_12779e4/, ledger 2.0.0-beta.522+12779e4.md lines 09:27 and 09:28 of 12-05); OTA after on .76: 12-03 22:31 OTA to 527+6dbfc28 ok, settings diff empty (ledger 2.0.0-beta.527 line 12-03 23:25). .63: USB --migrate from safeboot2 (521+4bf290c) to safeboot3 with the current tool (563 package) 12-05 09:31-09:32, 'Settings restored and verified', settings.ini diff 0, OTA after to 558+23d7cb5 09:32-09:34 rc 0 'settings: 156 keys, changed: none' (ledger 2.0.0-beta.563+81e62f1.md line 09:42). n=1 on .63 with the fixed tool; the 12-03 run-1 .63 migration lost its settings restore (see AC6 note).

2026-12-05 09:5x bench-tester: AC6 evidence. .63 on the beta.504+1d0c5e4 release image (partition_layout safeboot, assets flashed by USB first) migrated with flash_otgw --migrate to safeboot3, settings kept, OTA works afterwards: 12-03 retest (522+12779e4) 15:54 504 image, 15:57 --migrate, 'Settings restored and verified', 15:59 OTA ok 'settings: 157 keys, changed: none' (bench-63/2026-12-03_layout_migration/retest/, ledger 522+12779e4 line 09:27); repeated 12-05 09:35-09:41 with the 563-package tool: 504 image (device_info safeboot), --migrate to 563 safeboot3, settings.ini diff 0 vs original, OTA to 558+23d7cb5 rc 0 changed none (ledger 563 line 09:42). The first 12-03 run (1293924) lost the settings restore; fixed in 12779e4. Not tested (known limits, Robert via coordinator 09:44): a raw HTTP upload of a safeboot3 image to an old updater, and update.html. The OTA tool refuses a safeboot3 image on a safeboot unit with the --migrate text (ledger 563 line 09:42).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: 12939242d is ancestor of HEAD, earliest tag v2.0.0-beta.522; all 6 ACs ticked incl. bench (7bfc43673, d96590cf5) Commits: 12939242d. Earliest beta tag: v2.0.0-beta.522. Reason: Implemented, merged, shipped since beta.522; every AC has evidence. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: none.
<!-- SECTION:FINAL_SUMMARY:END -->
