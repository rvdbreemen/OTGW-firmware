---
id: TASK-3568
title: Drop the legacy pic16f88/gateway-4.3.hex and .ver from the LittleFS image
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-18T09:22:44Z'
labels:
  - littlefs
  - pic
dependencies: []
ordinal: 1463000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
LittleFS is full: 544 KiB assets + 96 KiB reserve = 640 KiB partition (build of b67ee4df3). pic16f88/gateway-4.3.hex (23524 B, 6 blocks) and gateway-4.3.ver (1 block) take 28 KiB. No code, test or script references them (git grep: only docs/c4/c4-code-web-assets.md:77-78 and the open question in docs/research/2026-10-14-4mb-ota-asset-options.md:182). Robert, interactive 10:22 (2026-12-18): 'Je mag de gateway-4.3.hex verwijderen uit de firmware.'
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 src/OTGW-firmware/data/pic16f88/gateway-4.3.hex and gateway-4.3.ver are removed; docs/c4/c4-code-web-assets.md and the research open question are updated
- [ ] #2 A build shows the LittleFS minimum image 28 KiB smaller than the build before (544 KiB at b67ee4df3)
- [ ] #3 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->
