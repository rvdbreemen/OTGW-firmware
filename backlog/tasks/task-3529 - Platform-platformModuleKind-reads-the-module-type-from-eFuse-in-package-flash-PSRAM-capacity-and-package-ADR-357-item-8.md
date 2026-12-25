---
id: TASK-3529
title: >-
  Platform: platformModuleKind() reads the module type from eFuse (in-package
  flash/PSRAM capacity and package), ADR-357 item 8
status: Done
assignee:
  - '@claude'
created_date: '2026-12-17T23:21:43Z'
updated_date: '2026-12-25T13:42:56Z'
field_updated_at:
  content: '2026-12-25T13:42:56.514Z'
  status: '2026-12-25T13:42:56.513Z'
labels:
  - combo
  - hardware
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1452000
workflow_history:
  - at: '2026-12-25T13:40:11Z'
    checked: {ac: [1]}
  - at: '2026-12-25T13:42:56Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-357 item 8 (Robert 2026-12-17: 'voeg eFuse uit lezing toe'). First record espefuse.py summary (read-only, via the bench-tester) for the bench LOLIN S3 Mini, S3 Mini Pro and OTGW32; then a helper in src/libraries/Platform/src/platform_esp32.h using esp_efuse_read_field_blob on the BLOCK1 flash/PSRAM capacity fields, 'unknown' when not burned; device/info chip_model_est from eFuse. Shared by TASK-3527 units and TASK-3528 (N8R8).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 espefuse summary of each bench module recorded in the task and ADR-357; host test maps those values to the module kinds; device/info shows the eFuse-based model on the bench units
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-17: unit 1 = tests/test_platform_module_kind.py (13 decode cases + reader-position check). Red before the fix: 14/14 fail (module_kind.h missing). Field positions and codes from esptool tool-esptoolpy espefuse/efuse_defs/esp32s3.yaml and esptool/targets/esp32s3.py get_chip_features. The IDF table of framework-arduinoespressif32-libs has no ESP_EFUSE_PSRAM_CAP_3, so the reader uses esp_efuse_read_block(EFUSE_BLK1, ...) at the esptool bit offsets. Open fact: the OTGW32 module part is not documented in the repo; 'ESP32-S3FN4' in OTGW-firmware.h:937 and boards.h:320 came from the size heuristic. The decoder handles both possibilities (in-package flash = 'flash', WROOM-1 N4 = 'bare'); the bench espefuse summary settles it.

2026-12-17: unit 2 = module_kind.h (pure decode) + platformReadModuleEfuse/platformModuleKind/platformModuleName in platform_esp32.h (esp_efuse_read_block EFUSE_BLK1 at 117/123/128/131/135/179) + device/info chip_model, module_kind, efuse_* raw codes (chip_model_est kept) + v2 Debug shows chip_model unless unknown. tests/test_platform_module_kind.py 14/14 green (was 14/14 red at 1b23293). evaluate --quick 0 failed. run_tests --changed 169081b: 346 files, 324 pass, 22 fail; the same 22 files fail on baseline 298d082 with identical counts per file (pre-existing, mostly missing rcssmin in the system python). docs/api/openapi.yaml already fails yaml.safe_load at line 199 on HEAD (pre-existing, not touched).

2026-12-17: ./build.sh exit 0 for 2.0.0-beta.650+13de3c2 (cloud). App 2310643 of 2424832 B (95.3%), +880 B vs beta.649+df04f34; RAM 146044 B unchanged. AC #1 still open, not self-verifiable here: espefuse.py summary (read-only) of the bench LOLIN S3 Mini, S3 Mini Pro and OTGW32 through the bench-tester, then device/info chip_model/module_kind/efuse_* on the same units must match. Expected: LOLIN/Pro flash-psram ESP32-S3FH4R2 (efuse 0/2/x/2/1); OTGW32 either 'flash' (in-package) or 'bare' (WROOM-1 N4); the result also fixes the 'ESP32-S3FN4' comments in OTGW-firmware.h:937 and boards.h:320.

2026-12-17 (with the TASK-3524 commit, beta.651): device/info chip_model_est now carries the eFuse part name and falls back to the size heuristic only when the eFuse reads unknown (ADR-357 item 8 says chip_model_est becomes the eFuse value; the first cut left it heuristic). Implementation note vs ADR-357 item 8: the reader uses esp_efuse_read_block at the esptool offsets instead of esp_efuse_read_field_blob, because the IDF table lacks PSRAM_CAP_3.

2026-12-17: renumbered from TASK-3521 (branch claude/modest-ramanujan-njefug) to TASK-3529, because dev created its own TASK-3521 while this branch was open. Commits before this one name the old id. ADR-354 (DIYLESS) is now ADR-357 for the same reason.

2026-12-18: bench tooling for AC#1: scripts/efuse_check.py compares an 'espefuse summary' (esptool v5) with /api/v2/device/info (raw codes efuse_*; PSRAM_CAP_3 folded in as bit 2 like platformReadModuleEfuse) and prints the ledger line and the CASES tuple for tests/test_platform_module_kind.py. tests/test_efuse_check.py 6/6 on real esptool 5.1.0 virtual-eFuse summaries (tests/fixtures/efuse/: FH4R2, S3R8, S3R16V, PSRAM_CAP_3). Cross-check: esptool 5.1.0 esp32s3.yaml start positions 117/123/128/131/135/179 equal the reader's offsets, and esptool's own decode (0b01=8M, 0b10=2M, 0b11=16M PSRAM; 0b010=4M flash) equals module_kind.h. Gotcha: esptool 5.1.0 + bitstring 5.0.0 fails to import BitStream; bitstring<5 fixes it. AC#1 itself still needs the bench units (via the coordinator).

Code landed 194f53f18 on origin/dev, only bench/field AC open, moved per Robert rule 17 Dec (coordinator approved 2026-12-19).

Code landed 194f53f18 on origin/dev, only bench/field AC open, moved per Robert rule 17 Dec (coordinator approved 2026-12-19).

Close review 2026-12-21 (otgw-docs, beta.694 public): NOT closed. Code 194f53f18 is in v2.0.0-beta.694, but AC1 is unfinished work, not a bench check: the espefuse summary of each bench module has to be recorded in this task and in ADR-357, and a public beta does not produce that data. Blocking AC: #1.

2026-12-24 11:10 (otgw-bench-63): .63, Classic with ESP32-S3 module, 2.0.0-beta.823+5d0cbb4. espefuse v5.3.1 summary, read only: PKG_VERSION=0, FLASH_CAP=4M (code 2), FLASH_VENDOR=XMC (1), PSRAM_CAP=2M (2), PSRAM_CAP_3=False, PSRAM_VENDOR=AP_3v3 (1). device/info reports the same five codes, chip_model ESP32-S3FH4R2, module_kind flash-psram; scripts/efuse_check.py exit 0. Tuple for tests/test_platform_module_kind.py: ((0, 2, 1, 2, 1), ("flash-psram", "ESP32-S3FH4R2", ...)). Still open for AC #1: the other bench modules, the ADR-357 text, and the host test case for this tuple if it is not there yet.

2026-12-24 16:02 (otgw-bench-unit2): unit 2, OTGW32 without PSRAM, 2.0.0-beta.803-benchonly3740+b68a1c9. espefuse v5.3.1 summary, read only: PKG_VERSION=0, FLASH_CAP=None (0), FLASH_VENDOR=None (0), PSRAM_CAP=None (0), PSRAM_CAP_3=False, PSRAM_VENDOR=None (0). device/info reports the same five codes, chip_model ESP32-S3, module_kind bare, flash 4 MB; scripts/efuse_check.py exit 0. The host test already has this tuple (tests/test_platform_module_kind.py:49, wroom_bare). One restart, settings equal, no crash log.

Why AC1 stays open: it asks for each bench module, and for the values in ADR-357. I found no ledger line for .76 today. .63 is done (11:10).

2026-12-24 19:11 (otgw-bench-tester): .76, OTGW32 without PSRAM, 2.0.0-beta.855+3ede088. espefuse v5.3.1 summary, read only: PKG_VERSION=0, FLASH_CAP=None (0), FLASH_VENDOR=None (0), PSRAM_CAP=None (0), PSRAM_CAP_3=False, PSRAM_VENDOR=None (0). device/info reports the same five codes, chip_model ESP32-S3, module_kind bare, flash 4 MB, psram_found 0; scripts/efuse_check.py exit 0. Same values as unit 2; the host test already has this tuple (wroom_bare). 174 settings and settings.ini equal, no crash log.

Limit: "None" also fits an eFuse that was never burned. The marking on the module was not read.

2026-12-25 otgw-docs, evidence opened and read back. #1: the espefuse values of the three units on the bench (the Original OTGW with S3 module and two OTGW32) are in this task and in ADR-357 (the last ones in 64ec2a4ff). On all three units device/info shows the same codes and the model from them: ESP32-S3FH4R2 on the Original OTGW, ESP32-S3 (bare) on both OTGW32 (build ledger lines of 2026-12-24 11:10, 16:04 and 19:11). tests/test_platform_module_kind.py holds both sets of values and is green in the full test run of 2.0.0-beta.883.

Limits: a LOLIN S3 Mini Pro, which the description names, is not one of the three units and was not read; neither was a module with 8 MB of PSRAM. All codes 0 on the OTGW32 also fits values that were never burned. All criteria are ticked; stays In Review, Done is for the coordinator.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
device/info names the ESP32-S3 module from its own eFuse codes, no longer from a guess on the memory size.

- #1: the espefuse values of the three units on the bench (the Original OTGW with S3 module and two OTGW32) are in this task and in ADR-357. device/info shows the same codes and the right model on all three (build ledger lines of 2026-12-24 11:10, 16:04 and 19:11). tests/test_platform_module_kind.py, 14 of 14 in the full test run of 2.0.0-beta.883, holds both sets of values.

Not verified: a LOLIN S3 Mini Pro, which the description names, and a module with 8 MB of PSRAM. Neither is on the bench. All codes 0 on the OTGW32 also fits values that were never burned. Follow-up: none. Done on the decision of the coordinator, 2026-12-25 14:40.
<!-- SECTION:FINAL_SUMMARY:END -->
