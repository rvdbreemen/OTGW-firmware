---
id: TASK-3026
title: >-
  Remote telemetry: a failed recorder init leaks the 8 KB heap ring on a
  no-PSRAM unit (local recording start)
status: Done
assignee:
  - '@claude'
created_date: '2026-11-22T02:13:00Z'
updated_date: '2026-12-07T19:03:41Z'
labels:
  - remote-telemetry
dependencies: []
priority: high
ordinal: 1127000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench .61 (no PSRAM), 2.0.0-beta.425+bbb803c, 2026-11-22 03:04 (OTGW-field-data/bench-otgw32/2026-11-22_telemetry-part1-bbb803c/steps.log): /api/v2/diag/recording start answered refused, reason 'allocation failed', ring_bytes 8192; maxblock fell 31732 -> 22516. remoteTelemetryLocalStart() mallocs the 8 KB heap ring and only then calls remoteTelemetryInitCore(); when that fails it returns DIAG_REFUSED_ALLOC without freeing the ring, and the next start overwrites remoteTelemetryRingHeap: 8 KB lost per attempt. PoC lane only (76747d8d8 is not on dev).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host test compiles the real remoteTelemetryLocalStart() with a failing recorder init and shows the leak on the old code (a malloc not freed after a refused start) and none on the fix
- [x] #2 A refused start leaves no ring allocated and status reports no ring; a later successful start still gets its ring
- [x] #3 esp32-combo build of the fix; bench on a unit shows a refused start no longer lowers maxblock
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-22 fix: remoteTelemetryLocalStart() runs remoteTelemetryInitCore() before it allocates the ring, so a refused start allocates nothing. Host test tests/test_remote_telemetry_local_start_leak.py compiles the REAL remoteTelemetryLocalStart/Stop: OLD code (bbb803c lane HEAD): FAILED (failures=2), 'a: r1=3 r2=3 live=2 ringcap=8192' (two refused starts leave 2 heap blocks, the ring points at 8 KB, as the bench's ring_bytes 8192); FIX: Ran 3 tests OK, 'a: live=0 ringcap=0', 'c: r=0 liveOn=1 cap=8192 liveOff=0' (a working start still gets its ring and the stop frees it). Also in this commit: localRecording.h:201 strcmp with literals (my 1505fb83d, evaluator PROGMEM FAIL) -> static const char arrays; evaluate.py --quick: Passed 96, Failed 0. Related tests green: test_local_recording_redaction, test_remote_telemetry_no_addresses, _one_recorder, _id, _tls_floor, _no_big_statics, _queue, test_tlsdyn_env_config. Not known yet: which allocation inside InitCore fails on .61 (no telnet line; the buffers ~15 KB or the 10 KB stack). AC3 waits for build + bench.

2026-11-22 bench .61 on 8ea73a3 (otgw-bench-tester, OTGW-field-data/bench-otgw32/2026-11-22_recording-refuse-8ea73a3/steps.log): AC3 FAIL. ring_bytes 0 now, but maxblock 31732 -> 7668 after the first refused start and stays (heap 24216, min_free 5404); /api/v2/device/info then answers 503 low heap. Cause: with the init first, remoteTelemetryInitCore() succeeded and kept the buffers (~14 KB) and the 10 KB task stack (31732 - 7668 = 24064 B), then the 8 KB ring did not fit (7668 < 8192): refused, recorder kept. On .61 no single block holds recorder + ring (~32.5 KB vs 31732). Fix: without PSRAM the start is refused (heap) before anything is allocated unless platformMaxFreeBlock() holds ring + buffers (if not yet made) + task stack (if not yet started) and the total keeps DIAG_REC_MIN_FREE_AFTER free. Test case d (block-cutting heap stub at the .61 numbers): on 8ea73a3 FAILED, 'd: r1=3 r2=3 live=2 ringcap=0' (= the bench); on the fix OK, 'd: r1=2 r2=2 live=0 ringcap=0'; a-c stay green. evaluate.py --quick Passed 96 Failed 0; 8 related telemetry/recording tests green. AC2 unticked: on 8ea73a3 the refused start held the recorder; it holds nothing again on the fix (test d), bench pending.

2026-12-07 otgw-architect: ADR text corrected per this task's bench: ADR-315 (Proposed) decision 10 and its ring-size bullet now say local recording without PSRAM is refused unless recorder buffers + 10 KB stack + 8 KB ring fit one block with 5120 B left, so in practice not available (all 3 starts refused on dc2cd78); README note on ADR-268 (Accepted, immutable) points there.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: tests/test_remote_telemetry_local_start_leak.py compiles the REAL remoteTelemetryLocalStart/Stop with a block-cutting heap stub. bbb803c code: FAILED (a: live=2 ringcap=8192, the leak); 8ea73a3: FAILED (d: live=2, recorder kept at the .61 numbers); fix dc2cd7835: Ran 4 tests OK (a/b live=0 ringcap=0; c: a working start gets its 8 KB ring and the stop frees it; d: refused for heap, live=0). AC2: test b and d (no ring and nothing allocated after a refused start), plus bench status ring_bytes 0 on dc2cd78. AC3: build 2.0.0-beta.427+dc2cd78 (image githash = HEAD, app 98.6 %, OTGW-build-artifacts/lane-5e-trim-dc2cd78/); bench .61 (otgw-bench-tester, OTGW-field-data/bench-otgw32/2026-11-22_recording-refuse-dc2cd78/steps.log): 3 refused starts, reason 'free heap would drop below 5120 B', ring_bytes 0, maxblock 28660 before and 26612-28660 after each (2 KB noise, nothing kept), /api/v2/device/info 200 x3. Before: bbb803c 31732 -> 22516 (ring kept), 8ea73a3 31732 -> 7668 + device/info 503 (recorder kept). evaluate.py --quick Passed 96 Failed 0. Not covered: local recording on a no-PSRAM unit is now refused outright where recorder + ring do not fit (on .61 always); it still works on PSRAM boards (checked on .63 in part 2).
<!-- SECTION:FINAL_SUMMARY:END -->
