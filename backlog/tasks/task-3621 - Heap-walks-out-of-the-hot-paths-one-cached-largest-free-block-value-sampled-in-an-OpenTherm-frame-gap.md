---
id: TASK-3621
title: >-
  Heap walks out of the hot paths: one cached largest-free-block value, sampled
  in an OpenTherm frame gap
status: To Do
assignee: []
created_date: '2026-12-20T20:15:00Z'
updated_date: '2026-12-22T12:10:08Z'
labels:
  - opentherm
  - performance
  - heap
milestone: 2.1.0
dependencies:
  - TASK-3522
priority: high
ordinal: 3614000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
platformMaxFreeBlock() is ESP.getMaxAllocHeap() = heap_caps_get_largest_free_block(), which on IDF 5 (TLSF) is understood to walk every heap block under the heap lock, a critical section that masks the OpenTherm interrupts on that core (not verifiable in the precompiled libs here; multi_heap.h refers to tlsf_walk_pool). The comment at helperStuff.ino:729 ('cheap, no umm free-list walk') dates from the ESP8266 and probably does not hold on the ESP32. Walks today, all on core 1: REST admission per request (restAPI.ino:104-110 via :3224, ADR-300), REST stream presize per response (webServerCompat.h:758), the MQTT bulk pacer per step (MQTTstuff.ino:2180-2183, ADR-265: drip, stats, sweep, SAT), the connect staging (:1944, :1960), the AP fallback guard, plus diagnostics (1 Hz watermark helperStuff.ino:735, TCP ring :709, stats/max_block, log lines). The per-message gates canPublishMQTT/canSendWebSocket/getHeapHealth read only the free heap (O(1)) and are not affected. Plan: measure first, then one cached value read by every gate and every diagnostic, refreshed 1 to 4 times a second by one sampler placed right after a completed OT master frame (loopOTDirect after handleMasterResponse, at least ~100 ms before the next master frame), with an immediate refresh when the live O(1) free heap fell by more than a threshold since the sample. Thresholds of ADR-300 and ADR-265 stay. Scenario 1 of the OT timing analysis 2026-12-20; related TASK-3522 (histogram), TASK-3620 (IRAM TX edge). Robert, 2026-12-20 (interactive): 'maak voor de heap-walk-optimalisatie een aparte taak aan.'
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Measured before the change (prerelease, cycle counter): duration of one platformMaxFreeBlock() call (p50, p99, max) and calls per second under the b642 poller load and an MQTT bulk phase, in the build ledger; the decision whether the walk is worth removing is written down with those numbers
- [ ] #2 One cached largest-free-block value with its sample age; every gate and diagnostic named in the description reads it; no platformMaxFreeBlock() call remains in a per-request, per-response or per-publish path (source gate test red on the old code)
- [ ] #3 The sampler runs at most 4 times a second, from the OpenTherm loop right after a completed master frame when OT-Direct runs, otherwise from the 1 s task; a drop of the live free heap by more than the documented threshold since the sample refreshes the cache at once
- [ ] #4 Behaviour kept: a REST burst under memory pressure is still refused with 503 and the MQTT pacer still holds bulk publishes when the block is small (host tests on the real gate functions with a forced cache value), ADR-300 and ADR-265 thresholds unchanged
- [ ] #5 Bench (bench-tester): walk calls per second before and after, and the TASK-3522 TX lateness histogram before and after, 3 runs each, decision rule from the timing analysis
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Part of epic TASK-3622 (bench handover, 2026-12-20): its plan gives the bench order and the builds to use for this task.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
