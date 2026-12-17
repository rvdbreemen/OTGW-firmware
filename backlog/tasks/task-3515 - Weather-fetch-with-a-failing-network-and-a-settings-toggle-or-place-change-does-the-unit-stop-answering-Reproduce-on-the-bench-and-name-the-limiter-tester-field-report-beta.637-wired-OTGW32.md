---
id: TASK-3515
title: >-
  Weather fetch with a failing network and a settings toggle or place change:
  does the unit stop answering? Reproduce on the bench and name the limiter
  (tester field report, beta.637, wired OTGW32)
status: To Do
assignee: []
created_date: '2026-12-17T19:59:05Z'
updated_date: '2026-12-17T21:04:19Z'
labels:
  - bug
  - needs-info
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1438000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Field report from a tester on beta.637, a wired OTGW32 (relayed by the coordinator, his words, not verified): the unit hung twice within about a day; the second time SAT stayed paused because it did not get the outside temperature from the weather service, he set the location again (no change), toggled the outside weather compensation setting, and the unit stopped answering (ping 100 percent loss, Home Assistant unavailable); the unit had been up less than 20 minutes. Trace at origin/dev d14d9678f and tag v2.0.0-beta.637 (otgw-architect, read only, no cause claimed): the weather fetch, the settings write and the webhook sender task have 0 changed lines between 637 and dev, so a bench run on beta.642 exercises the 637 code. This task is the investigation; a fix is a separate task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 AC1 success path and settings (bench-tester on .76, beta.642, weather enabled, valid place, 4 parallel REST pollers and one WebSocket client, 1 s ping): switch the weather setting off and on 3 times 10 s apart, write the same place twice (a no-op), write a changed place (starts a fetch 5 s later). Green = ping loss under 3 s, every 5 s REST probe answered within 5 s, crashlog none, lastreset unchanged, files and a table per step kept. Red = ping or REST stops for 10 s or more, or the unit resets: keep the run and record the second of each POST and of the 'Weather: fetching' line.
- [ ] #2 AC2 failing-fetch variants (DNS dropped, TCP connect dropped, server stalls), same green and red thresholds as AC1: run only if the bench-tester can do it without touching the router, the production network or other machines. If not, this AC is not ticked for the variants and they are listed under AC4 as not covered, said plainly.
- [ ] #3 AC3 result: if AC1 and AC2 are green, record 'not reproduced' with the tables and files. If either is red, name the limiter from counters taken during the run, not a guess: hd_min_free_heap and largest block per second around the fetch, hd_min_task and hd_min_phase (TASK-3499), a debug line at fetch start and end (prerelease only), the lwIP socket count; state which candidate it is: a DNS block on the webhook task, heap or largest-block starvation by HTTPClient and the socket, a loop stall in the settings flush, or another cause.
- [ ] #4 AC4 what was NOT covered, written in the task: the wired W5500 netif and DHCP DNS (the bench unit is on WiFi), the tester's Home Assistant polling, the failing-fetch variants if AC2 could not run them; plus the tester's later answers (uptime and bootcount before and after, lastreset, crashlog, power cycle needed or not, link LED, DNS, first hang) quoted as his words, not as facts.
- [ ] #5 AC5 only if red: name the fix options without choosing one: (A) require a minimum largest free block before a fetch, not only not HEAP_CRITICAL (SATweather.ino:487); (B) skip the fetch while another outbound job runs on the webhook task; (C) a literal-IP or cached fallback for the DNS step. Measure flash and RAM cost per option; KISS and YAGNI apply; no new counters unless AC3 shows they are needed. The fix itself is a separate task.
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

Reading, facts only, no cause claimed: (1) the weather fetch, the three toggles, the same-place and changed-place writes did not coincide with any loss; the red in this run (AC1 red condition: unreachable 10 s or more) came with the start of the parallel pollers on a unit without PSRAM, so the weather path is not shown to be the trigger on .76 over WiFi (n=1). (2) The signature (no reboot, REST 503 and errors, WiFi drops with AUTH_EXPIRE, NOT_AUTHED or GROUP_KEY_UPDATE_TIMEOUT, hd_min_free_heap down to 216, min block under 1 KB) matches TASK-3299 and the earlier beta.643 hang; the field report of this task has a wired unit, so it is a different network layer. (3) The AC3 limiter is not named: the candidates left are heap or largest-block starvation by REST load (admission and the starved-heap supervisor, ADR-300 and ADR-330) and the WiFi layer under it; DNS on the webhook task, HTTPClient and the settings flush are not shown to matter in this run. These reads are the author's, from relayed numbers.

rest_max_inflight reading, UNRESOLVED conflict with the code: the bench-tester reads from the 5 s rows that health said 4 while maxblk was 7668 (also just before the first hang) and that the value 1 appeared only when the health heap was under 22528 (22236, 21824 and rows in run A), i.e. it follows the free-heap threshold and not the maxblk threshold. The code at v2.0.0-beta.642 and at origin/dev gives 1 when EITHER test fails (restAPI.ino:130-145 and :4062; restGateDiag.h:35-36: maxblk under 8192 first, then free heap under 8192 + 14336 = 22528), so 4 at a maxblk of 7668 can only be true if the two numbers were not taken at the same instant, or 7668 is a latched minimum and not the value at that second, or the build differs. The health reply has no instantaneous maxblk field (it has heap and psram_maxblk), so the pairing came from two sources. Open check, for the bench-tester: record in the same second health.rest_max_inflight, health.heap, and the instantaneous largest block from telnet; until then TASK-3506 (health says 4, refusals follow) is neither confirmed nor refuted by this run.

Not covered by this evidence (AC4 list): a web UI tab with its own polling, a slow or failing weather fetch (DNS dropped, TCP dropped), the wired W5500 unit and its DHCP DNS, the tester's Home Assistant polling. No AC is ticked by this note: AC1 has a red result (caused by the pollers), AC2 was not run, AC3 limiter not named, AC4 and AC5 open.
<!-- SECTION:NOTES:END -->
