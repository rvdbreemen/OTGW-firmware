---
id: TASK-3375
title: >-
  device/info answers 503 low heap for a whole boot when the largest internal
  free block sits at 7668 (below 8192): 1 of 2 boots on 587, 0 of 5 on 581-586
status: To Do
assignee: []
created_date: '2026-12-10T13:33:20Z'
updated_date: '2026-12-22T12:09:54Z'
labels:
  - bug
  - heap
milestone: 2.1.0
dependencies:
  - TASK-3329
priority: high
ordinal: 1313000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench finding, 2026-12-10, unit .63, image 2.0.0-beta.587+3b5a669. Boot 1: /api/v2/device/info answered 503 'low heap' in 10 of 10 probes (14:03-14:05), /health 200, largest internal free block (maxblock) 7668 B, freeheap 24200 B. ADR-300 admits a REST request only above a measured memory need (the 8192 B floor on device/info is the one that refused it). Boot 2 of the SAME binary (soft reset 14:21:50): device/info 200 at all 14 samples, maxblock 12276-15860, settings diff empty, bootcount 68, no crashlog. Earlier builds: maxblock 9204-9716 on 586 at the same age; 0 of 5 boots on 581-586 showed the 503. The web UI polls device/info, so a stuck boot shows an empty or broken page for as long as maxblock stays under 8192. The src diff between 586 and 587 has no new allocation (checked: no new/malloc/heap_caps/reserve/vector/xTaskCreate lines; .bss 112584 -> 112560 B, .flash.text -200 B), so this is boot-to-boot variation (n=2), cause open. Bench-tester's table of earlier boots is to be attached. No code in this task until the capture is done.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Capture what holds the large internal blocks on a stuck boot: a heap_caps walk about 15 s after boot on a boot with maxblock under 8192, next to the same walk on a good boot of the same image, with the largest blocks and their owners named
- [ ] #2 Count how often a boot lands under 8192 over at least 10 boots of one image, and say which first-minute events (WiFi connect, MQTT connect, TLS connect, web UI polling) coincide with the loss of the large block
- [ ] #3 Decide the mitigation with its trade-off (allocate the owner early, lower the device/info floor, retry in the web UI, other) and put it to the maintainer; no code before that decision
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Numbers from the bench-tester table (14:20) and boot-2 report (14:32), unit .63, per boot: build, uptime, maxfreeblock B, freeheap B, device/info. 581 boot 59, 2h19: 11252, 20024, 200 (low watermark 7668). 584 boot 61, 1 min: 11252, 24072, 200 (wm 8692). 584, 2h34: 11252, 22140, 200 (wm 7668). 585 boot 63, 0 min: 9204, 20844, 200 (wm 11764). 585, 2 min: 12276, 23192, 200. 585, 52 min: 12276, 22228, 200 (wm 9716). 586 boot 65: 9204 at 0 min, 9716 in all 32 soak rows (1-32 min), freeheap 22044-22532, 200.

587 boot 1 (after an OTA, 14:02): maxblock 7668 (remote_telemetry.maxblock) in all 5+10 samples at 3-17 min, freeheap 24200 and 20952-23276, device/info 503. 587 boot 2 (soft reset 14:21:50): maxblock 49140 at 5 s, 13812 at 15 s, 12276 at 30 s, 15860 at 60 s, 15348 at 120 s, 14324 at 180-600 s, device/info 200 at all 14 samples. Unit .76 (584+d4c9b7a, no PSRAM, uptime 4h17): 13300, 34068, 200. Caveat: n=2 boots on 587; boot 1 came right after an OTA (settings, ring and telemetry connect timing differ from a soft reset). No mechanism is claimed, the cause is not established.

2026-12-11 otgw-docs. Field data from otgw-poc-dev's daily report of 2026-12-11, not re-measured by the coordinator or by otgw-docs (local: OTGW-field-data/remote-telemetry/daily_2026-12-11/INDEX.md; unit folder rexa, report.md). rexa (builds 574 and 584 swapped): the largest free block is 7,668 B on 994 of 1410 health lines. It fell from 13,300 B (10 Dec 22:19:15 CET) to 7,924 B at 04:01:14 and 7,668 B at 04:02:14 on 11 Dec, inside the minute of the first WiFi outage, and stayed at 7,668 B to the last line. 17 later REST 503 answers on 11 Dec (07:xx 7, 10:xx 1, 13:xx 3, 14:xx 6, last 14:23:43) fall in the stretch with the block constant at 7,668 B. The report calls this consistent with the 503 for a block under 8,192 B that this task describes, not proof: the REST gate counters are not in those events. INDEX.md also lists qtoe with a lowest largest block of 7,668 B (1254 lines). No AC ticked.

2026-12-22 (cloud session, Robert interactive: go for finding what splits the heap after setup(); no new task made, this one covers it). NARROWS THE SEARCH, from TASK-3652 bench on .63, beta.706, 8 boots: the largest block at the end of setup() was 23540 B on all 8 boots, good and bad, and 5 of 8 later sat at 7668 B. So the split happens after setup() returns, not during boot; the first-minute events of AC2 are the place to look (WiFi and MQTT connect, first TLS connect, web UI). It is not caused by the IRAM growth of beta.704 alone: 706 has no pad capture and still lands at 7668 B, and earlier builds did too (first record TASK-1736, beta.146).

Proposed order: (1) land the read-only block map of TASK-3329 (built 2026-12-09 on beta.581, only the task file is on dev), rebased on current dev; (2) take the map at the end of setup() and at 15 s, 30 s, 1, 2 and 10 min after boot, over at least 10 boots of one image, and compare a good boot with a 7668 B boot; (3) name the used block next to the 7668 B gap, then decide the fix (AC3, Robert). Related: TASK-3299.2 asks the same attribution question for a PSRAM unit; one capture can serve both. The small IRAM saving is TASK-3686 and does not solve this.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
