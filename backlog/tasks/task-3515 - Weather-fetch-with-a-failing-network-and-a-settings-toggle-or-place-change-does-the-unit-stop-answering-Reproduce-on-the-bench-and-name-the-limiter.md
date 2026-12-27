---
id: TASK-3515
title: >-
  Weather fetch with a failing network and a settings toggle or place change:
  does the unit stop answering? Reproduce on the bench and name the limiter
status: In Review
assignee: []
created_date: '2026-12-17T19:59:05Z'
updated_date: '2026-12-27T05:41:45Z'
field_updated_at:
  content: '2026-12-27T05:41:45.378Z'
  status: '2026-12-27T05:41:45.378Z'
labels:
  - bug
  - needs-info
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1438000
workflow_history:
  - at: '2026-12-24T20:14:12Z'
    checked: {ac: [1, 2]}
  - at: '2026-12-27T05:40:18Z'
    checked: {ac: [3, 4, 5]}
  - at: '2026-12-27T05:41:45Z'
    from: To Do
    status: In Review
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A wired OTGW32 can stop answering around a missing weather value and a settings change. Seen in the field; the details are kept in the local evidence folder and are not quoted here. Trace at origin/dev d14d9678f and tag v2.0.0-beta.637 (otgw-architect, read only, no cause claimed): the weather fetch, the settings write and the webhook sender task have 0 changed lines between 637 and dev, so a bench run on beta.642 exercises the 637 code. This task is the investigation; a fix is a separate task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 AC1 success path and settings, on an OTGW32 with RC2 or later, weather enabled, valid place, one WebSocket client, and never more requests at the same time than rest_max_inflight reports, 1 s ping: switch the weather setting off and on 3 times 10 s apart, write the same place twice (a no-op), write a changed place (starts a fetch 5 s later). Green = ping loss under 3 s, every 5 s REST probe answered within 5 s, crashlog none, lastreset unchanged, files and a table per step kept. Red = ping or REST stops for 10 s or more, or the unit resets: keep the run and record the second of each POST and of the 'Weather: fetching' line.
- [x] #2 AC2 the same steps while the fetch fails, same green and red limits as AC1: the unit itself gets a temporary fixed WiFi address with a DNS server that does not answer. Nothing changes on the router, the network or other machines. The settings are saved first and put back. Other ways to fail (TCP connect dropped, server stalls) are listed under AC4 as not covered.
- [x] #3 AC3 result: if AC1 and AC2 are green, record 'not reproduced' with the tables and files. If either is red, name the limiter from counters taken during the run, not a guess: hd_min_free_heap and largest block per second around the fetch, hd_min_task and hd_min_phase (TASK-3499), a debug line at fetch start and end (prerelease only), the lwIP socket count; state which candidate it is: a DNS block on the webhook task, heap or largest-block starvation by HTTPClient and the socket, a loop stall in the settings flush, or another cause.
- [x] #4 AC4 what was NOT covered, written in the task: the wired W5500 netif and DHCP DNS (the bench unit is on WiFi), the tester's Home Assistant polling, the failing-fetch variants if AC2 could not run them
- [x] #5 AC5 only if red: name the fix options without choosing one: (A) require a minimum largest free block before a fetch, not only not HEAP_CRITICAL (SATweather.ino:487); (B) skip the fetch while another outbound job runs on the webhook task; (C) a literal-IP or cached fallback for the DNS step. Measure flash and RAM cost per option; KISS and YAGNI apply; no new counters unless AC3 shows they are needed. The fix itself is a separate task.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Trace facts (otgw-architect, read at origin/dev d14d9678f; same code at v2.0.0-beta.637). The fetch runs on the webhook sender task (webhook.ino:280-304, :329-330; SATweather.ino:441-446), not on the loop task; the loop only sets a request flag (SATweather.ino:479-504) and reads the result through atomics (:576-587). Blocking inside the worker: DNS has no caller timeout, connect 2 s (SATweather.ino:383), reads 5 s per byte wait (:384). First try at 300 s or later after boot, then 60 s doubling (SATweather.ino:29, :559-571, :637, :665-673), so tries at about 300, 360, 480, 720 and 1200 s. A fetch is not started when the heap is HEAP_CRITICAL (:487-493); that check is at start only.

Settings writes: satweatherenable is one assignment (settingStuff.ino:1435), no restart, no service side effect; flushSettings writes settings.ini on the loop task after a 2 s debounce (settingStuff.ino:99-112, :1706-1707). The same place written again is a no-op that returns before locationChangedApply (settingStuff.ino:1687 against :1698), so 'set the location again, no change' does nothing. A changed place raises a flag and the loop starts a fetch after 5 s (settingStuff.ino:998, SATweather.ino:613-621). SAT's paused state is the outside-temperature hand-back (SATcontrol.ino:4677-4689 at dev, :4638-4639 at 637); it needs a boiler reply first (:4672), so a bench unit without a boiler cannot show it. Register entries named in those code comments (numbers only, not re-read in the register for this task): 57, 606, 623, 625, 629, 656, 658.

DNS wait, claim by the architect: lwip_getaddrinfo waits on a semaphore with no timeout (lwip api/netdb.c:495, api/api_lib.c:1333, api/api_msg.c:2246), ended only by the dns.c schedule (core/dns.c:1154-1219): 1+1+2+3 = 7 s per configured server, at most 3 servers = 21 s. These are ESP-IDF 5.5.1 sources in the PlatformIO package, not the exact compiled libs (the Arduino 3.3.5 prebuilt libs ship headers only). The coordinator opened platform_esp32.h:617-642 (src/libraries/Platform/src/platform_esp32.h) and it matches the wait comment; the dns.c lines were not opened by a second reader and stay the architect's claim until one does.

Wired unit facts, not verified on a unit: the W5500 driver makes a normal lwIP netif (EthernetESP32 Ethernet.cpp:239-266), the firmware turns WiFi off on the switch (Ethernet.ino:96-107), so Ethernet is the default netif; the DNS server table is global, from the DHCP lease (lwip dhcp.c:802-815) or from settings.eth.sDNS, falling back to the gateway (Ethernet.ino:63-72). A static IP with a wrong DNS would make every fetch try wait 7 s per server: a test candidate, not a finding.

Repro steps for the bench-tester (AC1/AC2): save settings first; weather enabled with a valid place; SAT on without simulation (simulation bypasses weather, SATcontrol.ino:3100); telnet debug capture, 1 s ping, health and device/info every 5 s (hd_min_free_heap, hd_min_task, hd_min_phase, largest block, bootcount, lastreset, crashlog), /api/v2/sat/weather every 10 s. Restart, wait past the first try at 300 s, then run the steps in AC1. If the unit stops answering do NOT power-cycle first: take USB serial or JTAG output, then read lastreset, crashlog and bootcount after the power cycle to tell a hang from a reboot. The bench-tester runs this as evidence only and ticks nothing; the task owner ticks the ACs.

Related, not duplicates: TASK-3299 (no-PSRAM unit heap minimum and ping loss under several web UI instances), TASK-3499 (heap minimum latch by task and phase), TASK-3506 (503 under bursts on a board without extra memory), TASK-3300 (switching weather off keeps the last outside value in use for up to 1 h). Not in scope: any ADR change, any fix, TASK-3300.

BENCH EVIDENCE 2026-12-17 (bench-tester numbers as relayed by the coordinator, n=1 each, unit .76 on beta.642, WiFi, no PSRAM; files OTGW-field-data/bench-76/b642_weather_repro/ and b642_pollers_ab/, ledger lines in OTGW-field-data/_builds/2.0.0-beta.642.md; the author did not open the files, the numbers are the bench-tester's). Weather and settings phase (AC1 first part): success path, 3 toggle cycles, same place twice, changed place: ping 0 lost, POSTs 200 in 39 to 129 ms, fetches 0.3 to 0.4 s. Green for the weather path. The unit became unreachable for 153 s later in the same run, 2 s after the 4 parallel pollers started and BEFORE the first toggle POST of that phase; it recovered by itself, no reboot (bootcount the same), wifi_outages 0 to 1, drop reason NOT_AUTHED, telnet maxblk 948 and 'loopMQTTDisc slowed to 10s (heap pressure)', hd_enter_critical 3, hd_rest_503 35, pollers 18 x 200, 18 x 503 and 42 other errors; also 21 x 503 on the 5 s poll in the first 5 minutes after boot (maxblk 7668 down to 948).

Run A (4 pollers, 0.2 s pause, 10 min, started at uptime 0:20, maxblk 18420, heap 34508): 1898 x 200, 633 x 503, 158 other errors; 3 hangs of 150 s, 208 s and 27 s, each self-recovered, no reboot; wifi_outages 1 to 4, reason AUTH_EXPIRE; hd_min_free_heap 1212 to 216; hd_rest_503 41 to 696; telnet 'CAP silence' at each hang; RSSI -69 to -84 dBm. Run B (2 pollers: health and device/info, 1 s pause, 10 min, after 5 min rest, maxblk 15348 to 20468): 1062 x 200, 28 x 503, 2 timeouts, one unreachable window of 9 s, the WebSocket client not dropped; wifi_outages 4 to 5, reason GROUP_KEY_UPDATE_TIMEOUT; hd_min_free_heap stayed 216; the 5 s rows show maxblk 8692 to 20468, never under 8192.

Reading, facts only, no cause claimed: (1) the weather fetch, the three toggles, the same-place and changed-place writes did not coincide with any loss; the red in this run (AC1 red condition: unreachable 10 s or more) came with the start of the parallel pollers on a unit without PSRAM, so the weather path is not shown to be the trigger on .76 over WiFi (n=1). (2) The signature (no reboot, REST 503 and errors, WiFi drops with AUTH_EXPIRE, NOT_AUTHED or GROUP_KEY_UPDATE_TIMEOUT, hd_min_free_heap down to 216, min block under 1 KB) matches TASK-3299 and the earlier beta.643 hang; this task is about a wired unit, so it is a different network layer. (3) The AC3 limiter is not named: the candidates left are heap or largest-block starvation by REST load (admission and the starved-heap supervisor, ADR-300 and ADR-330) and the WiFi layer under it; DNS on the webhook task, HTTPClient and the settings flush are not shown to matter in this run. These reads are the author's, from relayed numbers.

rest_max_inflight reading, UNRESOLVED conflict with the code: the bench-tester reads from the 5 s rows that health said 4 while maxblk was 7668 (also just before the first hang) and that the value 1 appeared only when the health heap was under 22528 (22236, 21824 and rows in run A), i.e. it follows the free-heap threshold and not the maxblk threshold. The code at v2.0.0-beta.642 and at origin/dev gives 1 when EITHER test fails (restAPI.ino:130-145 and :4062; restGateDiag.h:35-36: maxblk under 8192 first, then free heap under 8192 + 14336 = 22528), so 4 at a maxblk of 7668 can only be true if the two numbers were not taken at the same instant, or 7668 is a latched minimum and not the value at that second, or the build differs. The health reply has no instantaneous maxblk field (it has heap and psram_maxblk), so the pairing came from two sources. Open check, for the bench-tester: record in the same second health.rest_max_inflight, health.heap, and the instantaneous largest block from telnet; until then TASK-3506 (health says 4, refusals follow) is neither confirmed nor refuted by this run.

Not covered by this evidence (AC4 list): a web UI tab with its own polling, a slow or failing weather fetch (DNS dropped, TCP dropped), a wired W5500 unit and its DHCP DNS, Home Assistant polling. No AC is ticked by this note: AC1 has a red result (caused by the pollers), AC2 was not run, AC3 limiter not named, AC4 and AC5 open.

CORRECTION 2026-12-17 (replaces the paragraph 'rest_max_inflight reading, UNRESOLVED conflict with the code'; the bench-tester retracted his comparison after a same-second check of the existing files poll.jsonl and telnet.log in OTGW-field-data/bench-76/b642_weather_repro and b642_pollers_ab, numbers as relayed by the coordinator, files not opened by the author). The '7668' in his 5 s rows is device/info.maxfreeblock, not a health value and not hd_min_max_block: the handler allocates its snapshot first and reads the block afterwards (restAPI.ino:3639 make_shared, :3648 snap->maxFreeBlock = platformMaxFreeBlock(), origin/dev cd63421c5), so it is lower than the value the admission rule saw; health.rest_max_inflight comes from another request milliseconds earlier. The sentence 'health said 4 while maxblk was 7668' is retracted as a false comparison; 'the value follows the free-heap threshold and not maxblk' is not supported either: the code gives 1 when either threshold fails (restGateDiag.h:35-36).

Same-second result, bench-tester's reading: weather repro, 11 rows with blk 7668: health.heap 27092 to 33764 (above 22528) and telnet blocks 22516 to 26612, rest_max_inflight 4 = consistent with the code. The 9 post-boot 503 rows: rest_max_inflight 4, heap 25708 to 33764, blocks 18420 to 26612: consistent. Run A, 8 rows with blk under 8192: 7 consistent or inconclusive, 4 rows not closed (the rows at 213238, 213300 and 213740 with telnet block 3572, 7924 and 7668 half a second away and inflight 4; the row at 213940 with health.heap 22320, under 22528, and inflight 4); under 4 pollers the block went from 3572 to tens of thousands within 0.5 s, so the time distance of the data is too coarse. The REST BUSY gate lines show momentary blocks of 7668 and 7924 under load, so 7668 is a real momentary value, not a latched minimum. The restgate seq lines (restAPI.ino:2288) were not in the telnet capture (0 lines). Net: consistent with the code except 4 rows unresolved; a per-request log of in-flight count, largest block and free heap at the moment health answers is needed to close them (diagnostic idea, see TASK-3506; no code here).

2026-12-24 otgw-docs: AC1 and AC2 have a new text. Robert, interactive in the coordinator session, read back 14:24 on 2026-12-24: "Ja, beide (Recommended)", including a temporary fixed WiFi address on the bench OTGW32. The fixed address is needed because the firmware uses its own DNS setting only together with a fixed address (networkStuff.ino, applyWifiStaticIp). In the run on beta.642 the loss came with 4 parallel readers on a unit without PSRAM, the load fault of TASK-3299 and TASK-3704, not with the weather fetch. The run comes after the RC3 measurements.

Old text of AC1: AC1 success path and settings (bench-tester on .76, beta.642, weather enabled, valid place, 4 parallel REST pollers and one WebSocket client, 1 s ping): switch the weather setting off and on 3 times 10 s apart, write the same place twice (a no-op), write a changed place (starts a fetch 5 s later). Green = ping loss under 3 s, every 5 s REST probe answered within 5 s, crashlog none, lastreset unchanged, files and a table per step kept. Red = ping or REST stops for 10 s or more, or the unit resets: keep the run and record the second of each POST and of the 'Weather: fetching' line.

Old text of AC2: AC2 failing-fetch variants (DNS dropped, TCP connect dropped, server stalls), same green and red thresholds as AC1: run only if the bench-tester can do it without touching the router, the production network or other machines. If not, this AC is not ticked for the variants and they are listed under AC4 as not covered, said plainly.

Bench 2026-12-24, otgw-bench-tester: not reproduced. Unit .76 (OTGW32, WiFi, no PSRAM), 2.0.0-beta.855+3ede088, bench-request-3515-weather.md. SAT on without simulation, made-up places, one /ws client, telnet open, ping every second, one GET health every 5 s.

| | Part 1: the fetch works | Part 2: the fetch fails |
|---|---|---|
| Time | 20:49:10 to 20:56:59 | 20:57:44 to 21:05:56 |
| Weather fetches | 2, both good within 2 s | 5, each ended after 7 to 8 s: "no connection to the weather server" |
| Ping lost, .76 / reference unit | 0 / 0 | 0 / 0 |
| REST probes good | 94 of 94, slowest 0.10 s | 99 of 99, slowest 0.12 s |
| Slowest answer to a write | 0.11 s | 0.11 s |
| Boot counter, crash log | 405, empty | 406, empty |
| hd_min_free_heap at the end | 73288 B | 54340 B |
| Lowest largest block (1 s samples) | 36852 B | 34804 B |
| Verdict by the limits of the request | GREEN | GREEN |

Steps in both parts: weather off and on 3 times 10 s apart, the same place written twice, another place written. In part 2 the weather was switched off while a failing fetch was still running (21:02:35).
How it was made to fail: fixed address equal to the DHCP address and a DNS server on a documentation address that nobody uses, only on .76. Nothing changed on the router. Afterwards DHCP again; 174 settings and settings.ini equal.

NOT covered (AC4):
- a cable (W5500) and its DHCP DNS: .76 was on WiFi;
- a TCP connect that gets no answer, and a server that takes the connection and then says nothing;
- Home Assistant polling, and parallel pollers (the red run on beta.642 came with 4 of them);
- the paused SAT state after a missing outside temperature: it needs a boiler that answers;
- beta.637 itself: this is the state of 855, one run per part.

Evidence: OTGW-field-data/bench-76/3515/ (part1.out, part2.out, fixed.out, restore.out). The *.local files hold private values.

AC1 and AC2 ticked by otgw-docs after reading w.py, part1.out, part2.out, part1.json and part2.json. Against the text: RC2 or later (855), one /ws client, ping every second with 0 lost, 94 and 99 REST probes all good, the cause of the last reset and the boot counter equal before and after each part, no crash log, the settings put back. The unit reported rest_max_inflight 4; the script sends one probe and one write at the same time at most. In part 2 the write of the new place fell together with a fetch that had just started (21:03:41); the fetch for that place followed at 21:03:49. The task stays open: the test bench has no cable.

Evidence per criterion, 2026-12-27, collected by otgw-dev-2 and checked in the files by otgw-docs. #3: both parts are green and the note of 2026-12-24 says "not reproduced", with the table. Files: OTGW-field-data/bench-76/3515/part1.out (94 REST probes, none bad, slowest 0.104 s, ping lost 0) and part2.out (99 probes, none bad, slowest 0.122 s, ping lost 0). #4: the list "NOT covered (AC4)" in the same note.

#5: not applicable, AC1 and AC2 were green (decision of the coordinator, 2026-12-27, 06:41: this criterion holds only when a run is red). No fix options were written and nothing was measured for it. Still not proven: the report came from a gateway on a cable, and there is no such bench unit.

In Review, 2026-12-27, on the decision of the coordinator (06:44). Not proven: the case of the report itself. That gateway was on a cable, and the bench unit was on WiFi. Also not run: a connect that gets no answer, a server that takes the connection and then says nothing, Home Assistant and other programs that ask for data at the same time. One run per part, on beta.855 and not on RC4. "Not reproduced" does not say that the fault is gone; its cause is not known.
<!-- SECTION:NOTES:END -->
