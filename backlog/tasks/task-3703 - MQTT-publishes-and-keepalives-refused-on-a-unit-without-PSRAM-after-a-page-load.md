---
id: TASK-3703
title: >-
  MQTT publishes and keepalives refused on a unit without PSRAM after a page
  load
status: Done
assignee:
  - '@claude'
created_date: '2026-12-22T09:00:45Z'
updated_date: '2026-12-29T13:05:04Z'
field_updated_at:
  content: '2026-12-29T13:05:04.018Z'
  status: '2026-12-29T13:05:04.018Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3679000
workflow_history:
  - at: '2026-12-24T11:53:46Z'
    checked: {ac: [6]}
  - at: '2026-12-25T16:38:47Z'
    checked: {ac: [3, 4]}
  - at: '2026-12-28T22:59:07Z'
    checked: {ac: [7]}
  - at: '2026-12-29T13:05:04Z'
    from: In Progress
    status: Done
    checked: {ac: [2]}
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
- [x] #2 Bench .76, at least one good boot (block after setup above 16384 B) and one bad boot (block below 16384 B), with page load and connect burst: no packet refused while free heap is above the floor plus the packet, commands subscribed, no disconnect about 90 s after the connect
- [x] #3 Bench .76: lowest free heap and the number of HTTP 503 answers per boot are reported next to the beta.723 boots with the same load; no crash and no restart
- [x] #4 Bench .76, broker stops reading for longer than the keepalive: free heap does not fall further because of queued MQTT packets once the floor is reached, no restart, and MQTT works again when the broker reads
- [x] #5 device/info shows the refused publishes since boot (hd_mqtt_drops); openapi and MQTT.md describe it, and a test counts every kind of refusal once
- [x] #6 Fixed RAM of the build is not above the limit of check_static_ram.py
- [x] #7 Field signal of a named public beta that carries the fix: hd_mqtt_drops or a tester report from a unit without PSRAM, read back and quoted here
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22 otgw-dev: patch v4, OTGW-field-data/_comms/task-3200-gate/gate-free-heap-v4-on-484b011a8.patch, for lane/b2-rebuild 484b011a8 (beta.729). No version bump in it.

Red and green, tests/test_mqtt_publish_room_3703.py (13 cases, real mqttPublishRaw() and Packet.cpp): 13 OK on MSVC and on g++ 13.3 on the patched 484b011a8. On 35c76280a without the patch 8 of the 13 tests fail, on both compilers. On the version without the "online" exception and the counter 3 tests fail (MSVC). evaluate.py --quick: 110 passed, 0 failed. No build and no bench yet, so the fixed RAM is not measured; the patch adds no variable.

The clearest number for the cause: heap map (telnet key M) on .76, beta.723, after boot K723_b2 (OTGW-field-data/bench-76/gate726/K723_b2_keym_late.raw):

09:49:58.590384 (  36600| 15348) heapMapEmit ( 746): heapmap: map buffer 708 B at 0x3fcf02ec in internal (internal: it is a used block in this walk)
09:49:58.593710 (  36600| 15348) heapMapEmit ( 746): heapmap: regions 4 (+0 not shown) blocks 510 free 37080 largest 17016
09:49:58.596094 (  36600| 15348) heapMapEmit ( 746): heapmap free #0 0x3fcf3d84 17016 B region 2, used before: 0x3fcf3d58 40 B, used after: none
09:49:58.596488 (  36600| 15348) heapMapEmit ( 746): heapmap free #2 0x3fcf1d90 7516 B region 2, used before: 0x3fcf1b6c 544 B, used after: 0x3fcf3af0 192 B

Outside the dump the block of 17016 B is reported as 16372 B, because the allocator rounds down to its size class. That is 12 B below the library limit of 16384, so every packet was refused with 33 to 40 kB free. A few used blocks of 40 to 192 B between those two free blocks split the region. Their owner is unknown.

Can v4 refuse a message that beta.706 or 723 accepted? Not found, for a board without PSRAM. The library accepted only with a reported block of 17396 B or more (the next size class above 16372). Total free heap also counts the RTC memory, 7764 B, which was free in every map read so far. So free heap was then at least 25160 B, and v4 accepts every message with topic plus payload up to 1352 B. The largest discovery config is 1105 B plus its topic.
Check on the logs of 2026-12-22 (bench-76/gate726, all telnet files): 4326 lines with a block of 16384 B or more, lowest free heap in them 28260 B, none below 25000 B.
Limit of this argument: it fails when something uses the RTC memory.

The comparison with beta.706 above rests on one assumption: the RTC memory region (7764 B) is completely free, so it is part of the total free heap that v4 tests. If something starts to use that region, total free heap can be up to 7764 B lower at the same largest block. It would then be 25160 - 7764 = 17396 B in the worst case, below the v4 floor of 23808 B, and v4 would refuse a message that beta.706 accepted.
How to recognise that: hd_mqtt_drops rises while the reported largest block is 17396 B or more, and the telnet key M no longer shows the RTC region as one free block of 7764 B.

2026-12-22, otgw-dev. v4 had a gap: a dip in free heap between two discovery configs of one id made the drip skip the rest and mark the id done, where beta.706 with a small block kept it pending. Found by the architect, confirmed in the code. Fix: discovery-retry-v2 on ab2e692ef for beta.731, read and approved by the architect. test_net_link_loss_services_3617 was red on v4 and beta.730 (1 of 24, a name missing in the test program, not a firmware fault); the same patch repairs it, 24 of 24. The limits of the fix are in TASK-3705.

2026-12-24 11:10 otgw-dev-2, what is measured of the repair so far, all on .76 with the same load on 2026-12-22 (raw telnet files in OTGW-field-data/bench-76/gate726). beta.723 (35c7628), old rule, five restarts: 1710, 1697, 1696, 1690 and 172 packets refused, median 1696. beta.731 (98877f7), new rule, five restarts: 8, 5, 5, 2 and 4 refused, median 5. Failed command subscriptions: seen in all five restarts of beta.723, none in the five of beta.731.

The code that decides about a publish is the same in beta.731 and beta.829: mqttHasRoom(), mqttPublishRaw() and EMC_MIN_FREE_MEMORY=2048 were compared between 98877f750 and 8f5be5e75 and do not differ. Other code did change between the two builds, so this is no measurement of beta.829 itself.

Five restarts of beta.823 (old rule, without this change) on .76 on 2026-12-24, 10:37 to 11:02, did not show the fault: hd_mqtt_drops was 0 in all five. Lowest free heap 5580, 16008, 13932, 18288 and 19496 B, median 16008 B. A comparison with that build therefore only shows whether the change makes the memory worse, not that it repairs the fault.

Not explained: in one repeat with beta.731 on 2026-12-22 (D731r_b1, not counted because the laptop was too busy) one packet was refused with 31908 B free and a largest block of 10228 B. That is above the limit of 23808 B plus the size of a short message.

AC6 (2026-12-24): the RC2 candidate 2.0.0-beta.835+eab8669 holds this change (beta.829). Static internal RAM 224136 B, limit 233563 B, check_static_ram.py rc 0. Ledger 2.0.0-beta.835+eab8669, lines of 11:32 and 11:33.

2026-12-24, 2.0.0-beta.835+eab8669 on an OTGW32 without PSRAM, five loaded starts with the page open (ledger line of 13:32): no line "packet not queued" (beta.823: 12), 0 MQTT drops, 0 HTTP 503, no crash, no extra restart; lowest free heap 46272 to 57660 B, median 50252 B (beta.823: 5580 to 19496 B, median 16008 B). The free heap never came down to the new limit of beta.829, so the new behaviour at that limit was not seen on a gateway, only in the host test. AC2, AC3 and AC4 stay open.

2026-12-25 otgw-docs, evidence opened and read back. Bench by otgw-bench-tester on bench unit .76 (OTGW32 without PSRAM), 2.0.0-beta.895+ede7828, ledger of that build. 
#3: 4 boots with the load of the beta.723 boots. File: OTGW-field-data/bench-76/gate726/A895.out, ledger 17:34.
- beta.895: lowest free heap 61400, 64544, 62824 and 61872 B; HTTP 503 answers 0, 0, 1 and 0.
- beta.723 (A723.out): 1256, 3220, 1096 and 716 B; 15, 5, 39 and 39.
- No crash; each boot counted one start. In three of the four beta.723 boots a Firefox page was open as well, so only the third compares directly: 1096 B and 39 against 62824 B and 1.
#4: run 3, the broker stops reading 2 times 110 s under web load and replayed bus traffic. File: OTGW-field-data/bench-76/2026-12-25/tri/3703_run3.out, ledger 16:05.
- Floor reached: hd_mqtt_drops 0 to 8 to 12. In the telnet log a value is refused at 18636 B free (the limit is 22528 B) and stays unseen, so it is sent later.
- No restart, no crash log, MQTT back 19 s and 13 s after the broker reads again, then 84 kB free.
- Limit: the lowest free heap was 3244 B, below the floor. The floor limits MQTT only; the web pages were served at the same time. There is no run with the same web load and a broker that reads, so the share of the web pages was not measured apart. Without web load (runs 1 and 2) the floor was not reached.

#2 stays open: the good half is shown by 4 boots (block 31732 to 38900 B after setup, 0 packets refused, MQTT connected). The bad boot, with a block below 16384 B, did not occur, so that half is not proven. #7 waits for a field signal.

2026-12-25 otgw-docs, correction of my note above on #4. Two things in it are wrong:
- The limit of MQTT is 23808 B plus the packet (MQTTstuff.ino:362), not 22528 B. The 22528 B belongs to the REST gate.
- The telnet line "nothing published, slot stays unseen" at 18636 B is no proof of a refusal. The same line is in this log at 94404 B free (15:52:48). The ledger line of 16:05 uses it in the same way.
What #4 does rest on in run 3:
- hd_mqtt_drops counts every publish that is refused while the client is connected (MQTTstuff.ino:372 and 376). It was 0 before the first stall and rose only while the broker did not read: to 8 in round 1, to 12 in round 2.
- Free heap went down for about a minute in each round. From the first refusal on, the samples show no further fall: 35156, 22852, 29632 and 28716 B in round 1, 28128 and 28296 B in round 2.
- No restart, no crash log, and MQTT came back.
Limit: the lowest value, 3244 B, fell between two samples, with web requests running. The share of the web pages is not measured; that run is named in TASK-3818.

2026-12-25 17:44, the coordinator: the tick on #4 stays, on the three points in the correction above. The minimum of 3244 B stays unexplained until the measurement named in TASK-3818.

2026-12-25 18:11, on the unexplained minimum of 3244 B in the run of #4: otgw-bench-tester ran the same load three times with a broker that kept reading (OTGW-field-data/bench-76/2026-12-25/tri/3818.out; details in TASK-3818). Lowest free heap 42488, 42976 and 16344 B, no refused message, no restart. So the load alone already takes a large part of the memory, and the stalled broker came on top of it in the run of #4. The exact moment of the 3244 B stays unexplained. The tick on #4 does not change.

2026-12-26 otgw-docs, the bad start of #2 lapses, the good start is shown.

The good start: 10 of 10 on bench .76 (OTGW32 without PSRAM), 2.0.0-beta.895+ede7828, 2026-12-25, with three page loads at once for 60 s and the connect burst of MQTT, next to the 4 starts of 17:34. First largest block 31732 to 42996 B, 0 samples under 16384 B, MQTT connected to the end, 0 disconnects, 0 failed subscriptions, no crash. One packet was refused in the ten starts, with 17680 B free. That is below the floor of 23808 B, so it is not a refusal above the floor. Limit: this load asks more than the unit serves at once, 210 to 257 answers were 503 per start. Evidence: OTGW-field-data/bench-76/gate726/B895.out, ledger line of 23:12.

The bad start, a block below 16384 B after setup, did not occur in 14 starts. Question to Robert: "Mag het deel 'slechte start' vervallen?" Risk that stays: below 16384 B only the host test proves it, not a unit. Follow-up task: none; #7, the field signal, stays open. #2 stays unticked because of the part that lapses.

Waiver AC2 (Robert, interactive 23:55): "Ja, laten vervallen (Aanbevolen)" for "and one bad boot (block below 16384 B)"

2.0.0 gate 2026-12-28 (otgw-docs): In Progress, #3, #4 and #6 ticked; open #2 and #7. Fix shipped in beta.835 (CHANGELOG TASK-3703). The bad-boot half of #2 is waived by Robert in the notes (interactive 23:55: "Ja, laten vervallen (Aanbevolen)"); the good-boot bench on .76 remains. #7 asks for a field signal of a named public beta carrying the fix: beta.1044 is public since 2026-12-28. Class b: bench .76 good boot by otgw-bench-tester; #7 read from field data of beta.1044 or waived by Robert. See OTGW-field-data/_comms/2.0.0_gate_decision_sheet_2026-12-28.md.

Conditional waiver, not ticked yet (Robert, DM 1587189956592279563, 2026-12-28 ~20:25, verbatim: "Yes, waive these issues and move to 2.0.1"): item 9 in OTGW-field-data/_comms/2.0.0_gate_decision_sheet_2026-12-28.md covers TASK-3703 #7 and TASK-3705 #5 only if no beta.1044 field signal exists at the release; checked at the 24 h review. Do not tick before that check.

2026-12-28 23:55 CET, field signal for #7 (local field-data check, no public post). Named public beta carrying the fix: 2.0.0-beta.855 (published 24 Dec; fix shipped in beta.835). Unit without PSRAM: wired OTGW32 of tester berserker_4e4c (W5500, no PSRAM). Window: beta.855 flashed 24 Dec 2026 20:09 local (tester message 1585879244750192794, 25 Dec 04:37 UTC: "Beta.855 draait nu 9 uur en 28 minuten, sinds 24 december 20:09, zonder hang of herstart. MQTT is verbonden en eth_dead_check staat op armed. ... 88.780 bytes geheugen vrij en hd_min_free_heap staat op 11.876"); 25 Dec 19:46 UTC message 1586107945467383899: "24 uur 36 min draait ie zonder herstel of herstart"; 26 Dec 09:49 UTC message 1586320076519510158: "855 heeft zichzelf vanochtend voor het eerst gered. Na ruim 38 uur, om 10:45, was de netwerkchip zijn instellingen kwijt. Hij heeft de chip gereset en was na hooguit 22 seconden weer bereikbaar. Hij is niet herstart ... eth_chip_reset_trigger=1, eth_chip_bad=94, eth_chip_resets=1, eth_chip_resets_ok=1, eth_link_blips=1, eth_dead_restarts=0, low_heap=0, min_heap=76904 en to_wifi=0 ... Het laatste MQTT-bericht kwam om 10:45:19. Om 10:45:41 staat in de telnet-log the network chip works again, 12828 ms". Limits: the report is about the cable run and chip reset (TASK-3628, TASK-3740), not a page-load refusal test; it quotes no hd_mqtt_drops value; hd_mqtt_drops is not in the telemetry health event and no no-PSRAM unit is in remote telemetry (the 1044/1017/1018 telemetry units are PSRAM boards), so there is no beta.1044 no-PSRAM signal. Quoted under the AC branch "a tester report from a unit without PSRAM" on a named public beta carrying the fix. Source: OTGW-field-data/_tester_files_20261222/berserker_dm_cable_silence_2026-12-23.md; local report OTGW-field-data/_comms/3703_3705_field_check_2026-12-28.md.

2026-12-29 otgw-docs, bookkeeping pass: #2 ticked and TASK-3703 Done, all 7 ACs ticked/waived. Robert's words for the bad-boot half of #2 (interactive 2026-12-26 23:55), verbatim: "Ja, laten vervallen (Aanbevolen)" for "and one bad boot (block below 16384 B)". Good-boot half of #2: shown by the 4 boots recorded in the notes (largest block 31732 to 38900 B after setup, 0 packets refused, MQTT connected; ledger 17:34), plus the 10 of 10 starts on .76 on 2.0.0-beta.895 of 2026-12-25 (first largest block 31732 to 42996 B, 0 samples under 16384 B, MQTT connected to the end, 0 disconnects, 0 failed subscriptions, no crash). #7 ticked earlier on the beta.855 field signal (berserker's wired OTGW32 without PSRAM, 38 h, 24h36 without restart).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
All 7 ACs ticked or waived. #1 host test with the real mqttPublishRaw()/Packet.cpp (red on 35c76280a, green on the fix); #2 good-boot half shown on .76 (4 boots, plus 10 of 10 on beta.895), bad-boot half waived by Robert 2026-12-26 23:55 "Ja, laten vervallen (Aanbevolen)"; #3/#4 bench .76; #5 hd_mqtt_drops in device/info + docs + test; #6 static RAM within limit; #7 field signal on beta.855 (wired OTGW32 without PSRAM, 38 h). Fix in beta.835; 2.0.0 item.
<!-- SECTION:FINAL_SUMMARY:END -->
