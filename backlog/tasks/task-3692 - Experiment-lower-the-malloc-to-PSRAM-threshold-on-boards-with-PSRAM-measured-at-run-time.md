---
id: TASK-3692
title: >-
  Experiment: lower the malloc-to-PSRAM threshold on boards with PSRAM, measured
  at run time
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-22T02:11:41Z'
updated_date: '2026-12-22T15:22:10Z'
labels:
  - firmware
  - heap
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3678000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
malloc requests of 4096 B and less come from internal RAM first. A lower limit (heap_caps_malloc_extmem_enable) moves the web send buffers and REST snapshots to PSRAM. Expected: lower peaks per REST request; no idle gain is proven and it does not explain the 7668 B state. Prerelease only: a debug route sets the limit at run time, default 4096, so nothing changes for users. Side effect: the 4096 B OTA buffer moves as well, so an update always runs at 4096. TASK-988 asked the same question and was closed without a measurement. Part of the heap lane Robert ordered on 2026-12-22 (interactive, 01:48): "Voer ALLE voorstellen uit."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The route exists only in prerelease builds, refuses a board without PSRAM and values outside its range, and the default stays 4096 (host test)
- [x] #2 An OTA update always runs with the limit at 4096
- [ ] #3 Bench Classic S3, one boot, alternating arms, at least 30 samples per arm: result written down against the go line fixed before the run
- [ ] #4 Decision to Robert: ship through an ADR that amends ADR-053 and ADR-263, or remove the route
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Landed on dev with aed94ad3e (2.0.0-beta.736), pushed 2026-12-22 16:05:21, alpha message 1584950023442010163. Build: ino.bin sha256 7bc47a827171. evaluate.py --quick on aed94ad3e: 110 passed, 0 warnings, 0 failed. Short bench check of that binary PASS on .63 (Classic S3, PSRAM) and .76 (OTGW32, no PSRAM): over the web app and filesystem, MQTT connected, page 200, no crash log, settings diff empty.

AC1: tests/test_heap_diag_dram_and_psram_limit.py, class Limit, OK: prerelease only; authentication, board and range (1024 to 4096) are checked before the limit is set. These are checks on the source text. On the bench the default read 4096 on both units, and .76 answered 409 "This board has no PSRAM" to limit=2048 and kept 4096.

AC2: test_an_ota_upload_sets_the_default_before_update_begin is OK (source text: _handleUploadStart sets the default before Update.begin). Not run on a unit with a lowered limit; add that to the AC3 run. Open: AC3 (the A/B run on the Classic S3) and AC4 (decision by Robert). No effect has been measured.
<!-- SECTION:NOTES:END -->
