---
id: TASK-3499
title: >-
  Heap diagnostic: latch task name and loop phase at each IDF heap minimum under
  4 KB from a 100 ms timer (hd_min_task, hd_min_phase), diag only
status: To Do
assignee: []
created_date: '2026-12-17T06:04:42Z'
updated_date: '2026-12-17T08:06:54Z'
labels:
  - heap
  - diag
  - bug
milestone: 2.0.0
dependencies:
  - TASK-3299.1
priority: medium
ordinal: 1383000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Instrument that settles the idle heap dips on the no-PSRAM bench unit .76 (analysis in the notes of TASK-3299.1, commit b6fbe8ac8): hd_min_free_heap fell to 2044 with no WiFi outage and later to 148 with the first outage, while the loop-sampled dip snapshot read 10024 and 6660, so no sampler sees the moment (helperStuff.ino:734, 753-768; platform_esp32.h:412). Add a diag-only latch: a 100 ms timer reads the IDF minimum, and at each new minimum under 4096 B it records the current task name and the loop phase (MQTT connect stage, drip tick, weather start, REST build, none) as device/info fields hd_min_task and hd_min_phase. No behaviour change, no new allocation after init, bounded RAM, no String, ADR-146 and ADR-180 apply. Robert rule (relayed by the coordinator 2026-12-17): heap dips are fixed before the sales start. Plan only: not in the C1 candidate, no build now. Parent context: TASK-3299, TASK-3299.1.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test or simulation shows the latch records task name and phase at a forced new minimum under 4096 B and stays unchanged above it, red on the old code and green on the fix
- [ ] #2 device/info carries hd_min_task and hd_min_phase; openapi, MQTT docs and the device-info test list them
- [ ] #3 No new allocation after init, no String in the timer path, RAM and flash delta stated from the build output
- [ ] #4 Bench (bench-tester, .76): an idle poll over at least 60 min with the full device/info kept on any event shows whether the dips name a task and phase, or states that none occurred in the window
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-17 otgw-dev, PLAN ONLY (coordinator order: task note, no code, no build, nothing run on hardware). Sources opened this session at origin/dev 5dc542d41: helperStuff.ino:731-768 (sampleHeapWatermark at 1 Hz, sampleHeapDip once per loop pass), OTGW-firmware.h:651-666 (iDip fields), platform_esp32.h:335-386 (platformFreeHeap, heap window monitor), restAPI.ino:3886-3910 (hd_ device/info fields), the analysis in the TASK-3299.1 notes. Why the existing samplers miss the event: hd_min_free_heap is the IDF native minimum over all tasks, so it SAW 712 B, but it carries no name; hd_min_max_block is read at 1 Hz; the dip snapshot hd_dip_* is taken by the loop task once per pass on a new loop-seen lowest value, so a transient while loop() is blocked or shorter than a pass is seen by no sampler.

RANKED SUSPECTS for the 712 B dip on the no-PSRAM bench unit (beta.641, uptime 1h30; 33 KB of 34 KB idle free heap taken and released within 5 s). All INFER, none proven: (1) a second heavier REST or WebSocket consumer that coincides with the 5 s poll; (2) the 5-minute MQTT publish burst in do5minevent (MQTTstuff.ino:2430, 2440, 2655), settled by broker timestamps; (3) an MQTT reconnect or discovery re-queue; (4) the TASK-3429 psramhold route with caps=internal (restAPI.ino:2398-2441), check first in the device/info counters of that run; (5) an NTP resync, low. Ruled out on that unit: the weather fetch (lat and lon are 0.0, SATweather.ino:666), the daily and hourly publishes, the do15minevent writes. The latch is meant to replace this ranking by one name and one phase.

DESIGN (diag only, compiled only when _VERSION_PRERELEASE is defined, same precedent as tcpRingTick in helperStuff.ino:758, so a release build carries zero cost). (a) One esp_timer, periodic 100 ms, created once at init; the callback allocates nothing, uses no String, logs nothing. (b) Each tick it reads the internal free heap and the since-boot IDF minimum (the shim must NOT be inside a heap window: platformHeapWindowActive() makes the minimum window-local, platform_esp32.h:355-374; open point, read the shim value when no window runs) and stores {free, hd_phase, name of the task on the other core} in a ring of 16 entries (1.6 s of history). (c) When the IDF minimum has dropped since the last tick AND is under 4096 B, the latch copies the ring entry with the LOWEST free (the deepest sampled tick, not the tick that noticed the drop) into hd_min_task (char[16], copied once with pcTaskGetName), hd_min_phase (enum, PSTR names: none, mqtt_connect, mqtt_5min, drip_tick, weather, rest_build, ws, other), plus the free value of that tick and its age in ms; later lower minima replace it, equal or higher ones do not. (d) hd_phase is one volatile uint8_t, written at the start and end of the named stages (single-byte store, no lock); a race only blurs a label. (e) Fields appear in device/info next to hd_min_free_heap (restAPI.ino:3886); openapi, MQTT docs and the device-info test list them.

LIMITS, stated up front. The callback runs in the esp_timer task, so xTaskGetCurrentTaskHandle() would always name esp_timer; the task name therefore comes from the OTHER core (xTaskGetCurrentTaskHandleForCore) and the phase byte covers the loop task. This is a 100 ms SAMPLE: a spike shorter than 100 ms moves the IDF minimum but the ring may only show the tick after it, which is why the latch stores the tick age. NOT VERIFIED: that xTaskGetCurrentTaskHandleForCore is declared in the pinned S3 libs (core 3.3.5, IDF 5.5.1; the S3 libs tree was not found on this laptop in this session, so first implementation step is a grep of task.h and sdkconfig.h there; if the API is missing the fallback is phase bytes only, no task name); whether heap_caps_get_free_size and heap_caps_get_minimum_free_size take the heap lock for more than a few microseconds; the esp_timer task priority effect on loop jitter. A failed-allocation callback was considered and rejected: it fires only when an allocation FAILS, and a 712 B dip survived.

COST, ESTIMATES (to be measured, not facts): RAM about 16 ring entries x 8 B = 128 B plus the latch about 40 B plus the esp_timer object about 100 B once at init, so under 300 B internal RAM, bounded, zero allocation after init. CPU: 10 callbacks per second with two heap counter reads, one task-handle read and one ring store, a few microseconds each, below 0.01 percent of one core; AC3 measures it with the cycle counter around the callback (mean and max over 60 min) and takes the flash and RAM delta from the build size report, not from this estimate.

PROOF, red on a seeded dip. Host test (AC1): the latch logic lives in a header-only pure function that takes the tick inputs (free, IDF minimum, phase, other-core task name) so the real code runs on the host. Seeded dip: 20 ticks at 30000 B free, then 3 ticks at 3000, 2500 and 3500 with minimum 2500, phase rest_build, task async_tcp, then recovery: expect hd_min_task async_tcp, hd_min_phase rest_build, free 2500, age 0. Stay-unchanged case: minimum never under 4096 (4200) leaves the latch empty. Replace rule: a lower minimum replaces, an equal one does not. RED on the old code means the function and the device/info fields do not exist (compile error, field absent); to show the test bites, mutants must turn it red: threshold changed to a larger value, the ring pick changed from lowest to newest, the replace rule changed from lower to any. Bench (AC4, bench-tester): (1) baseline idle poll of at least 60 min with the latch in: fields empty unless a real dip occurs, and the full device/info kept on any event; (2) the seeded dip on hardware: the TASK-3429 psramhold route with caps=internal drives internal free to about 2 KB for a moment, so hd_min_task and hd_min_phase must then be filled and name the REST handler path. That proves the chain end to end; it does NOT identify the real culprit, which only a natural dip can. Recommendation: build it as above, prerelease only, after the C1 candidate. Not re-run today: tests, build, hardware. Sign 2026-12-17

Addition 2026-12-17 (coordinator): the latch also records the REST in-flight count and the WS client count at the latch moment, as hd_min_rest and hd_min_ws, read from restInFlightNow() and webSocketClientCount(), the same two counters sampleHeapDip already reads at helperStuff.ino:760-766, because suspect 1 (a second REST or WebSocket consumer) is the likeliest. Two small fields next to hd_min_task and hd_min_phase; device/info, openapi, MQTT docs and the device-info test list gain them. Implementation is NOT started: it waits for the bench-tester request-path log and MQTT timestamps (they settle suspects 1 to 4 for free) and for the coordinator word after the next candidate.
<!-- SECTION:NOTES:END -->
