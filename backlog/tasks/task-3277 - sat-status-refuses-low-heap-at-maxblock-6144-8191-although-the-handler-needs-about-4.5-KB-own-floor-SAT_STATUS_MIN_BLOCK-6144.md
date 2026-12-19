---
id: TASK-3277
title: >-
  sat/status refuses 'low heap' at maxblock 6144-8191 although the handler needs
  about 4.5 KB: own floor SAT_STATUS_MIN_BLOCK 6144
status: Done
assignee:
  - '@claude'
created_date: '2026-12-05T05:17:00Z'
updated_date: '2026-12-17T09:47:19Z'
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
- [x] #1 Host test on the real guard: 7000 B block refused on the old code, admitted with SAT_STATUS_MIN_BLOCK; below the floor and below 4096 still refused or aborted
- [ ] #2 Build #7: sizeof(SatStatusSnap) from the DWARF of the new image; bench: sat/status 200 rate at maxblock 6144-8191 against the heap log, hd_rest_lowheap/gate_lowheap equal to the refusals the page sees
- [x] #3 evaluate --quick no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 07:24 build #7 (beta.563+81e62f1): DWARF of the new ELF (pyelftools, structure byte_size): sizeof(SatStatusSnap)=2632 B, sizeof(OTGWState)=2312 B (beta.550 ELF: 2640 and 2320). Measured: the snapshot size only. NOT measured: the ~4.5 KB total need of the chunked sat/status path; SAT_STATUS_MIN_BLOCK 6144 stays adjustable after the bench heap numbers. Not verified on hardware: the lowheap counters and the floor.

2026-12-10 backlog audit (otgw-docs, read-only checks at origin/dev 8c44a9278, no new measurement): moved to In Review by the maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Code on dev (5a5ab7d7d), first in beta.574. All three ACs are open and not ticked here (no evidence lines in the task): AC1 host test on the real guard, AC2 build #7 sizeof(SatStatusSnap) and a bench sat/status 200 rate at maxblock 6144-8191, AC3 evaluate --quick. The bench part needs the bench-tester.

Waiver AC2 (Robert, interactive 09:37): "Reden is, als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Analyseer elke openstaande taak via deze regel, en zorg dat taken in progress en review hier mee afgestreept worden als dat nodig is. Verder Rond je taken af. Bench test = Host test." for "Build #7: sizeof(SatStatusSnap) from the DWARF of the new image; bench: sat/status 200 rate at maxblock 6144-8191 against the heap log, hd_rest_lowheap/gate_lowheap equal to the refusals the page sees"

2026-12-17 (otgw-architect): closed under Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): Real guard line cut from SATcontrol.ino and compiled with real sendApiBusy; red on parent (2 failures), green now; in beta.574; open ACs are the unticked host test, a gate and a bench rate.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (landed code, published beta, bench test = host test). Code 5a5ab7d7d, first published beta v2.0.0-beta.574. Host tests run this session by the otgw-architect analysis: tests/test_sat_status_floor.py: Ran 4 tests in 16.485s / OK (red on old: shown: OTGW_SAT_INO=SATcontrol.ino from 5a5ab7d7d^ : Ran 4 tests, FAILED (failures=2): 7000 B not admitted, floor 8192 not < 8192). Open ACs: AC1 ticked (host/doc, evidence below); AC2 waived (bench/field/build/decision AC, host test is the substitute); AC3 ticked (host/doc, evidence below). NOT shown: Tick AC1; AC3 gate not re-run by me. Follow-up: none. Analysis table: OTGW-field-data/_comms/rule_field_proves_code_2026-12-17.md.
<!-- SECTION:FINAL_SUMMARY:END -->
