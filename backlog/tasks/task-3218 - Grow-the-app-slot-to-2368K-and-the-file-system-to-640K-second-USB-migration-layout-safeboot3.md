---
id: TASK-3218
title: >-
  Grow the app slot to 2368K and the file system to 640K (second USB migration,
  layout safeboot3)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-03T12:08:00Z'
updated_date: '2026-12-03T12:21:00Z'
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
- [ ] #1 Partition CSV and every mirror carry the new numbers (tests/test_partition_mirrors.py green)
- [ ] #2 A unit on safeboot, safeboot2 or legacy is refused over OTA and by the flash tools with a --migrate hint (host tests red then green)
- [ ] #3 check_app_size gate and build.py LittleFS budget use 2368K/640K; build passes the 98 percent gate
- [ ] #4 evaluate.py --quick shows no new FAIL
- [ ] #5 Bench: USB --migrate from beta.521 layout on .63 and .76, settings kept, OTA after (bench-tester)
- [ ] #6 Bench: a unit on the beta.504 release image (v2.0.0-beta.504 assets flashed by USB first, safeboot table) is migrated with flash_otgw --migrate to safeboot3, settings kept, OTA works afterwards (bench-tester; gates the beta publish)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan 13:25: new table app0 0x100000/0x250000 (2368K), spiffs 0x350000/0xA0000 (640K), layout word safeboot3; safeboot2 and safeboot stay recognised as old layouts needing --migrate (flash_otgw.sh/.bat, ota_flash.py, update.html). Mirrors per tests/test_partition_mirrors.py. LittleFS budget 580 KiB <= 640K. ADR-316 (Proposed, otgw-architect). Public path is beta.504 safeboot -> safeboot3 in one migration; safeboot2 was never published (2 bench units only).
<!-- SECTION:NOTES:END -->
