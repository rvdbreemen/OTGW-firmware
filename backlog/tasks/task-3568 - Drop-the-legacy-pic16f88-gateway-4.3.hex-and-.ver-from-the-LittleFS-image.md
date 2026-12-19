---
id: TASK-3568
title: Drop the legacy pic16f88/gateway-4.3.hex and .ver from the LittleFS image
status: Done
assignee:
  - '@claude'
created_date: '2026-12-18T09:22:44Z'
updated_date: '2026-12-19T13:41:09Z'
labels:
  - littlefs
  - pic
milestone: 2.0.0
dependencies: []
ordinal: 1463000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
LittleFS is full: 544 KiB assets + 96 KiB reserve = 640 KiB partition (build of b67ee4df3). pic16f88/gateway-4.3.hex (23524 B, 6 blocks) and gateway-4.3.ver (1 block) take 28 KiB. No code, test or script references them (git grep: only docs/c4/c4-code-web-assets.md:77-78 and the open question in docs/research/2026-10-14-4mb-ota-asset-options.md:182). Robert, interactive 10:22 (2026-12-18): 'Je mag de gateway-4.3.hex verwijderen uit de firmware.'
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 src/OTGW-firmware/data/pic16f88/gateway-4.3.hex and gateway-4.3.ver are removed; docs/c4/c4-code-web-assets.md and the research open question are updated
- [x] #2 A build shows the LittleFS minimum image 28 KiB smaller than the build before (544 KiB at b67ee4df3)
- [x] #3 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-18 10:34: build.bat esp32-combo at 3cfc7b052 (beta.662): rc=0, 'LittleFS minimum image size: 520 KiB (partition 640 KiB)' (544 KiB at b67ee4df3, 24 KiB smaller; the AC said 28 KiB, the image builder counts metadata blocks so the gain is 24 KiB), 'LittleFS budget OK: 520 KiB assets + 96 KiB reserve <= 640 KiB partition', 'Build completed successfully'. evaluate.py --quick: Failed 0, Health Score 100.0%. git grep gateway-4.3: only the answered research note. Bench pending (with TASK-3565/3566).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
pic16f88/gateway-4.3.hex and gateway-4.3.ver removed from the LittleFS image; docs/c4/c4-code-web-assets.md and the research note updated (Robert, interactive 10:22 on 2026-12-18: 'Je mag de gateway-4.3.hex verwijderen uit de firmware.'). Evidence 2026-12-18 10:34: build.bat esp32-combo at 3cfc7b052 (beta.662) rc=0, LittleFS minimum image 520 KiB against 544 KiB before, budget OK (520 KiB assets + 96 KiB reserve <= 640 KiB partition); python evaluate.py --quick Failed 0, Health Score 100.0%; git grep gateway-4.3 shows only the answered research note. Accepted discrepancy: AC2 says 28 KiB smaller, the measured gain is 24 KiB because the image builder counts metadata blocks; accepted by the coordinator, the ticked AC text is not reworded. Not verified: bench (pending with TASK-3565 and TASK-3566).
<!-- SECTION:FINAL_SUMMARY:END -->
