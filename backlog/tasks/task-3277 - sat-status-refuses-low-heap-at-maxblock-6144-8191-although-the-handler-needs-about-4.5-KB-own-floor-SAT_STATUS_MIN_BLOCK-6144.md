---
id: TASK-3277
title: >-
  sat/status refuses 'low heap' at maxblock 6144-8191 although the handler needs
  about 4.5 KB: own floor SAT_STATUS_MIN_BLOCK 6144
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-05T05:17:00Z'
updated_date: '2026-12-05T06:25:00Z'
labels:
  - rest
milestone: 2.0.0
dependencies: []
ordinal: 1257000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench 2026-12-05 .63 build 557 (~20 KB free, maxblock 7.7-13 KB): in one 375 px load all 41 sat/status requests over 60 s returned 503 low heap, sat/weather 200 14/14; the SAT page got no status and no tune card (the TASK-3179 tune card missing failures). Guard SATcontrol.ino satSendStatusJSON: platformMaxFreeBlock() < 8192, the device/info floor. The handler is chunked; its only large allocation is SatStatusSnap (2640 B, DWARF beta.550). Own floor 6144 (above the 4096 abort floor). Value to be confirmed against the bench-tester 2 s heap log.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real guard: 7000 B block refused on the old code, admitted with SAT_STATUS_MIN_BLOCK; below the floor and below 4096 still refused or aborted
- [ ] #2 Build #7: sizeof(SatStatusSnap) from the DWARF of the new image; bench: sat/status 200 rate at maxblock 6144-8191 against the heap log, hd_rest_lowheap/gate_lowheap equal to the refusals the page sees
- [ ] #3 evaluate --quick no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 07:24 build #7 (beta.563+81e62f1): DWARF of the new ELF (pyelftools, structure byte_size): sizeof(SatStatusSnap)=2632 B, sizeof(OTGWState)=2312 B (beta.550 ELF: 2640 and 2320). Measured: the snapshot size only. NOT measured: the ~4.5 KB total need of the chunked sat/status path; SAT_STATUS_MIN_BLOCK 6144 stays adjustable after the bench heap numbers. Not verified on hardware: the lowheap counters and the floor.
<!-- SECTION:NOTES:END -->
