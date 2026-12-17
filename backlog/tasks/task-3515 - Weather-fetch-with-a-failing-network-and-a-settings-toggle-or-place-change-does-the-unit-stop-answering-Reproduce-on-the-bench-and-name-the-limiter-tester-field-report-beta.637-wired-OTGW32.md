---
id: TASK-3515
title: >-
  Weather fetch with a failing network and a settings toggle or place change:
  does the unit stop answering? Reproduce on the bench and name the limiter
  (tester field report, beta.637, wired OTGW32)
status: To Do
assignee: []
created_date: '2026-12-17T19:59:05Z'
updated_date: '2026-12-17T19:59:52Z'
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
<!-- SECTION:NOTES:END -->
