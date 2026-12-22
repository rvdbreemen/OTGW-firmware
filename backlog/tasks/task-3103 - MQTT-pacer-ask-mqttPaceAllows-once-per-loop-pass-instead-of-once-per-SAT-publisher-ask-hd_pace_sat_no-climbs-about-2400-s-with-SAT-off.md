---
id: TASK-3103
title: >-
  MQTT pacer: ask mqttPaceAllows() once per loop pass instead of once per SAT
  publisher ask (hd_pace_sat_no climbs about 2400/s with SAT off)
status: To Do
assignee: []
created_date: '2026-11-26T11:17:00Z'
updated_date: '2026-12-22T11:59:02Z'
labels:
  - perf
milestone: 2.1.0
dependencies: []
ordinal: 1166000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found on the T2 bench (.63, 2.0.0-beta.450+944e29d): hd_pace_sat_no grows about 2400/s with SAT off, hd_pace_sat_live stays 1. Every SAT shadow publisher asks satOutboxFull() on every loop pass (SATmqttPublish.cpp:104..314) and a refusal asks mqttPaceAllows() (MQTTstuff.ino:2118) = MQTTclient.queueSize() + ESP.getMaxAllocHeap() (heap free-list walk under the heap lock, platform_esp32.h:339), the old gate read only mqttOutboxDepth(). Proposal: evaluate mqttPaceAllows() once per loop pass and let all askers read the cached answer (the pass boundary already exists: s_satPublishDeferred reset at SATmqttPublish.cpp:60-62). Cost is estimated, not measured.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Measured cost of the asks before and after (asks per second, microseconds per mqttPaceAllows() call, loop-task share) on the same unit and build flags
- [ ] #2 hd_pace_sat_no growth with SAT off explained (outbox criterion or block criterion) with the outbox depth and max block values at the time
- [ ] #3 Host test on the real code: one evaluation per pass, same yes/no answers as before at the pass boundary, liveness bound (MQTT_PACE_MAX_WAIT_MS) unchanged
- [ ] #4 Own bench by the bench-tester: MQTT 100 %, PINGRESP, heap flat, counters before/after
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Bench numbers (bench-tester, .63 beta.450+944e29d, 12:17-12:18): hd_pace_sat_no +238577 in 60 s (~3976/s), hd_pace_sat_live 1 constant, outbox depth 0, largest block 19444 flat = hd_min_max_block, so the block criterion (MQTT_PACE_MIN_BLOCK 20480, SATmqttPublish.h:107) refuses every ask; only the 5 s liveness bound (MQTT_PACE_MAX_WAIT_MS) lets publishes go.

Scope added 2026-11-26 (coordinator, decision A for T2): (1) calibrate MQTT_PACE_MIN_BLOCK against the steady largest block of .63 (19444) and .61 (to measure), floor 16384 = espMqttClient refusal limit (Helpers.h); (2) answer why hd_pace_sat_live stays 1 (what is counted: ++s_satPaceLive only in the forced branch, SATmqttPublish.cpp, and s_satPaceWaitSinceMs resets whenever a pass defers nothing, satPublishDeferredClear): show it on a host run, not by argument; (3) measured cost of the heap walk before/after.

AC2 input, 2026-12-22 (heap lane, bench-tester run on .63, 2.0.0-beta.706+b190fb2, BLE on, one boot, six alternating arms of 240 s with a full discovery republish in each). Pacer on (arms 1, 3, 5): 39 to 40 configs, median interval 6.0 s. Pacer off (arms 2, 4, 6): 186 to 188 configs, median 1.0 s. hd_pace_drip_live rose by 40 in arm 3 (76 to 116, 40 configs) and by 39 in arm 5 (116 to 155, 39 configs): every config went out through the liveness bound, none on a yes of the gate. Largest internal block at the end of the six arms: 13300, 13812, 11252, 13812, 10228, 10228 B, all below MQTT_PACE_MIN_BLOCK (17408), so the block criterion refuses by itself. The outbox depth at the refusals was not logged. No refused packet in the telnet log of the whole run (1124 "Sending MQTT" lines, 0 "packet not queued"). Data: OTGW-field-data/bench-63/b706_heaplane_20261222/run2/.

Which value does espMqttClient compare with 16384? The LARGEST FREE BLOCK, not the free heap, and the larger one of internal RAM and PSRAM: Helpers.h:18 `std::max(ESP.getMaxAllocHeap(), ESP.getMaxAllocPsram())`, compared in Packets/Packet.cpp:315 with EMC_MIN_FREE_MEMORY = 16384 (Config.h:32). Our pacer compares internal RAM only: mqttPaceAllows() (MQTTstuff.ino:2182) reads platformMaxFreeBlock() (platform_esp32.h:343-345) = ESP.getMaxAllocHeap() = heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL) (Arduino core Esp.cpp:171-173).

Conclusion per board class. (a) Board WITH PSRAM: the pacer tests the wrong quantity for its stated reason. The comment at SATmqttPublish.h:104-106 says the client refuses below 16384, but on .63 the client also counts PSRAM (about 260 to 304 kB free there), so it refuses nothing while the internal block is 10 to 14 kB. The reason for the limit does not hold there. (b) Board WITHOUT PSRAM: getMaxAllocPsram() returns 0 (Esp.cpp:196-201), both sides read the same value and the reason holds. The client really refuses: .76 on beta.709+480d07b, boot 6, largest block 14836 B: 472 "packet not queued" lines against 517 "Sending MQTT" lines in about 2.5 minutes, with 40 kB of free heap (bench-76/b709/telnet_boot6.log). This is the refusal that TASK-3200 describes; Robert dropped that task on 2026-12-16 because the bench could not reproduce it, and this boot does show it. Boot 3 had 1 such line, boot 4 had 2, boot 5 none.

Consequence for the fix (proposal, not decided): do not only lower the number. Let the pacer read the same measure as the client, plus a separate floor for internal memory, because the TCP and WiFi buffers of a burst can still use internal RAM on a board with PSRAM. That floor needs its own measurement, including a boot with a largest block of 7668 B. On boards without PSRAM the limit cannot go below 16384 while the library keeps its own limit. This needs the ADR-265 amendment and Robert's yes. ADR-265 is Accepted (2026-11-26); the lines "still Proposed" in its Status section describe amendments made on 2026-11-25, before the acceptance.

Warning for every bench criterion: hd_mqtt_drops does NOT count packets that the client refuses. Only canPublishMQTT() raises it, at HEAP_CRITICAL (helperStuff.ino:1341-1345); a refusal in mqttPublishRaw() only prints a line through PrintMQTTError(), and only when MQTT debug is on. In the .76 boot with 472 refusals the counter read 0. "0 MQTT drops" from this counter alone is therefore no evidence; count the "packet not queued" lines with MQTT debug on.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
