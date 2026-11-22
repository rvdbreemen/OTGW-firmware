---
id: TASK-3031
title: >-
  Remote telemetry: on a PSRAM board the local recording start is refused
  because the recorder init takes the PSRAM first (regression of TASK-3026)
status: Done
assignee:
  - '@claude'
created_date: '2026-11-22T08:27:00Z'
updated_date: '2026-11-22T09:15:00Z'
labels:
  - remote-telemetry
dependencies: []
priority: high
ordinal: 1130000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench .63 (PSRAM 2 MB), 2.0.0-beta.428+f74dba3, 2026-11-22 09:27 (otgw-bench-tester, part 2a): POST recording start refused twice, reason 'allocation failed', ring_bytes 0, psram_free 1400396, health queue_slots 128 (464a188: 45). e9a4c799a (TASK-3026) moved remoteTelemetryInitCore() before the ring allocation for every board; on PSRAM the init sizes the send queue to the free PSRAM minus 160 KB, so the 1.5 MB PSRAM ring no longer fits.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host test models a PSRAM board (one PSRAM block, the init sizing its queue to what is free): the start gets its PSRAM ring and the queue is sized on the rest; red on f74dba3
- [x] #2 The no-PSRAM cases of tests/test_remote_telemetry_local_start_leak.py stay green
- [x] #3 Bench .63: recording start OK on the fixed image, ring in PSRAM, queue slots as before the regression (~45)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-22 fix: on PSRAM boards remoteTelemetryLocalStart() allocates the PSRAM ring (once, reused) before remoteTelemetryInitCore(); without PSRAM the TASK-3026 order and gate stay. Test case e in tests/test_remote_telemetry_local_start_leak.py (one PSRAM block 1.93 MB, the init sizing its queue to free PSRAM minus 160 KB, up to 127 x 4144 B): f74dba3 FAILED 'e: r=3 ringcap=0 queue=526288' (= the bench: 128 slots, ring refused); fix OK 'e: r=0 ringcap=1572864 queue=193296' (~46 slots, 464a188 had 45); a-d green. evaluate.py --quick Passed 96 Failed 0; 8 related tests green. Cause: my TASK-3026 change e9a4c799a applied the init-first order to every board; .61 (no PSRAM) could not show it. dev a2cbf9da5 has no such queue (code check sent to the coordinator).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: test case e (PSRAM block 1.93 MB, init sizing its queue to free PSRAM - 160 KB): f74dba3 FAILED 'e: r=3 ringcap=0 queue=526288' (= bench: 128 slots, ring refused), fix b28e00591 OK 'e: r=0 ringcap=1572864 queue=193296'. AC2: cases a-d green in the same run. AC3: bench .63 on 2.0.0-beta.429+b28e005 (otgw-bench-tester, OTGW-field-data/bench-63/2026-11-22_b28e005-part2a/): recording start 'started', ring_bytes 1572864 in PSRAM, health queue_slots 43 (planned 43), 30 min, ring_blocks 136, dropped 0. evaluate.py --quick Passed 96 Failed 0.
<!-- SECTION:FINAL_SUMMARY:END -->
