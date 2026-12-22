---
id: TASK-3703
title: >-
  MQTT publishes and keepalives refused on a unit without PSRAM after a page
  load
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-22T09:00:45Z'
updated_date: '2026-12-22T09:10:33Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3679000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On an OTGW32 without PSRAM MQTT can be out of service for minutes, up to a whole boot, while 30 kB or more of heap is free. espMqttClient refuses every packet except CONNECT when the largest free block is below 16384 B (Packet.cpp:311-316). A page load after a restart splits the memory, so values, command subscriptions and keepalives are refused. The connection drops about 90 s after the connect; that a refused keepalive causes the drop is inferred from the timing.

Reproduced on bench unit .76 with beta.723 (2026-12-22, OTGW-field-data/bench-76/gate726): S723 b1 to b3, page load right after the restart, about 1700 refused packets a boot and a lost connection. With the load 15 s later (D723 b1 to b3): 1160, 10 and 1679 refused, connection lost in b1 and b3.

Fix: without PSRAM mqttPublishRaw() asks for 23808 B total free heap plus the packet, and a block that holds the packet. The library limit goes to 2048 B. The retained "online" status needs only the block. Refusals count in hd_mqtt_drops. With PSRAM nothing changes.

History: TASK-3200 was closed on 2026-12-16 as Won't do (Robert: "Fix laten vallen (Won't do)"). On 2026-12-22 Robert chose "A. Fix nu, in B2 (Recommended)" (interactive, 09:48, question 16, relayed by the coordinator), knowing that the rule deviates from ADR-167 and that the lowest heap with real traffic is not measured. ADR-368 (architect) records the decision.

Not covered: the network outage of .76 after a page load (1 to 4 minutes without any answer). This fix does not claim to solve it; it has its own task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test with the real mqttPublishRaw() and Packet.cpp: red on 35c76280a, green on the fix, on MSVC and g++
- [ ] #2 Bench .76, at least one good boot (block after setup above 16384 B) and one bad boot (block below 16384 B), with page load and connect burst: no packet refused while free heap is above the floor plus the packet, commands subscribed, no disconnect about 90 s after the connect
- [ ] #3 Bench .76: lowest free heap and the number of HTTP 503 answers per boot are reported next to the beta.723 boots with the same load; no crash and no restart
- [ ] #4 Bench .76, broker stops reading for longer than the keepalive: free heap does not fall further because of queued MQTT packets once the floor is reached, no restart, and MQTT works again when the broker reads
- [x] #5 device/info shows the refused publishes since boot (hd_mqtt_drops); openapi and MQTT.md describe it, and a test counts every kind of refusal once
- [ ] #6 Fixed RAM of the build is not above the limit of check_static_ram.py
- [ ] #7 Field signal of a named public beta that carries the fix: hd_mqtt_drops or a tester report from a unit without PSRAM, read back and quoted here
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22 otgw-dev: patch v4, OTGW-field-data/_comms/task-3200-gate/gate-free-heap-v4-on-484b011a8.patch, for lane/b2-rebuild 484b011a8 (beta.729). No version bump in it.

Red and green, tests/test_mqtt_publish_room_3703.py (13 cases, real mqttPublishRaw() and Packet.cpp): 13 OK on MSVC and on g++ 13.3 on the patched 484b011a8. On 35c76280a without the patch 8 of the 13 tests fail, on both compilers. On the version without the "online" exception and the counter 3 tests fail (MSVC). evaluate.py --quick: 110 passed, 0 failed. No build and no bench yet, so the fixed RAM is not measured; the patch adds no variable.
<!-- SECTION:NOTES:END -->
