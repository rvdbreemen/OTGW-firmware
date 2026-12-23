---
id: TASK-3693
title: >-
  Heap diagnostics: report free internal memory without RTC RAM next to the
  present value
status: Done
assignee:
  - '@claude'
created_date: '2026-12-22T02:14:16Z'
updated_date: '2026-12-23T07:57:22Z'
labels:
  - firmware
  - heap
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3679000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
getFreeHeap() and getMaxAllocHeap() count MALLOC_CAP_INTERNAL, which includes about 7.7 kB of RTC FAST RAM. A largest block of 7668 B is that RTC region, so the real DRAM block is smaller and unseen. Add the DMA-capable figure as a diagnostic only. It must never feed a gate: plain malloc can use RTC RAM, and gating on the smaller figure would bring back the device/info 503 fixed in TASK-3652. The block map itself is TASK-3329, the MQTT gates are TASK-3103. Part of the heap lane Robert ordered on 2026-12-22 (interactive, 01:48): "Voer ALLE voorstellen uit."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The new figure is in the diagnostics output and the present fields keep their name and meaning
- [x] #2 No admission or pacing gate reads the new figure (source test)
- [x] #3 The field is documented in the API docs with what it counts
- [x] #4 Bench: on both board classes the difference with the present figure is the free RTC region (about 7.7 kB)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Landed on dev with aed94ad3e (2.0.0-beta.736), pushed 2026-12-22 16:05:21, alpha message 1584950023442010163. Build: ino.bin sha256 7bc47a827171. evaluate.py --quick on aed94ad3e: 110 passed, 0 warnings, 0 failed. Short bench check of that binary PASS on .63 (Classic S3, PSRAM) and .76 (OTGW32, no PSRAM): over the web app and filesystem, MQTT connected, page 200, no crash log, settings diff empty.

AC1: dram_free is in /api/v2/device/info (restAPI.ino) next to internal_free, and dram_free plus dram_maxblk are in the prerelease debug output; test_the_present_fields_keep_their_source is OK. AC2: test_every_use_is_an_output_field is OK, it reads every .ino and .h file. AC3: docs/api/README.md:254 and docs/api/openapi.yaml:939. File: tests/test_heap_diag_dram_and_psram_limit.py, 6 tests OK on 82272efca.

AC4 measured by the bench-tester on 7bc47a827171: .63 internal_free 29240 and dram_free 21480, .76 internal_free 39012 and dram_free 31252; the difference is 7760 B on both. Folders bench-63/b736_aed94ad and bench-76/b736_aed94ad. The bench-tester ticks AC4.

2026-12-23 bench-tester: AC4 ticked. Raw files re-read: .63 internal_free 29240, dram_free 21480; .76 internal_free 39012, dram_free 31252; difference 7760 B on both (one reading per unit, 736+aed94ad, bench-63/b736_aed94ad/info_736.jsonl and bench-76/b736_aed94ad/check.json).

2026-12-23 otgw-docs: AC4 ticked by the bench-tester (2e8d56747). All four criteria met, Done.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: dram_free is in /api/v2/device/info next to internal_free, the present fields keep their name. AC2: source test, no gate reads the field. AC3: docs/api/README.md and openapi.yaml (tests/test_heap_diag_dram_and_psram_limit.py, 6 OK on 82272efca). AC4: .63 29240 against 21480 B and .76 39012 against 31252 B, 7760 B on both (b736_aed94ad), ticked by the bench-tester. Landed with aed94ad3e.
Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
