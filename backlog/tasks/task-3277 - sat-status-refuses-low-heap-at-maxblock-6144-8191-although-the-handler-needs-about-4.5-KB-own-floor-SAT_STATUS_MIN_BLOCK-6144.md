---
id: TASK-3277
title: >-
  sat/status refuses 'low heap' at maxblock 6144-8191 although the handler needs
  about 4.5 KB: own floor SAT_STATUS_MIN_BLOCK 6144
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-05T05:17:00Z'
updated_date: '2026-12-10T19:40:28Z'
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

2026-12-10 backlog audit (otgw-docs, read-only checks at origin/dev 8c44a9278, no new measurement): moved to In Review by the maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Code on dev (5a5ab7d7d), first in beta.574. All three ACs are open and not ticked here (no evidence lines in the task): AC1 host test on the real guard, AC2 build #7 sizeof(SatStatusSnap) and a bench sat/status 200 rate at maxblock 6144-8191, AC3 evaluate --quick. The bench part needs the bench-tester.
<!-- SECTION:NOTES:END -->
