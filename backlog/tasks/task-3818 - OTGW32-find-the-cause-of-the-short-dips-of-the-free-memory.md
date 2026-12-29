---
id: TASK-3818
title: 'OTGW32: find the cause of the short dips of the free memory'
status: To Do
assignee: []
created_date: '2026-12-24T11:55:06Z'
updated_date: '2026-12-29T23:26:25Z'
field_updated_at:
  content: '2026-12-29T23:26:25.443Z'
labels:
  - memory
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3774000
workflow_history:
  - at: '2026-12-24T11:55:07Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
At rest without a page beta.835 on .76 dipped from 96944 B to 79004 B free within a second (start 3, 12:35:29); the lowest value counter then said 33096 B, which may be a sum of different moments. Beta.823 had 908 B left in one dip. Cause unknown. Plan: OTGW-field-data/_comms/plan_heap_dip_cause_2026-12-24.md.

Robert, interactive in the coordinator session, 12:52 on 2026-12-24: "Ja, in 2.0.0 (Recommended)". Measure first, decide on a repair afterwards.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Packets per second and free memory are measured next to each other on .76, with a network capture, and the dips are matched with what happened in that second
- [ ] #2 The cause is named with evidence, or the notes say which causes are ruled out and what is still open
- [ ] #3 The result with a proposal (repair, or accept with the reason) is put to Robert before any code changes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 (otgw-heap), a second case for this task: OTGW32 without PSRAM (.76), 2.0.0-beta.895+ede7828, the heavy run of TASK-3703 criterion 4. The broker stopped reading, three web clients asked for pages almost without a pause, and Home Assistant was reported as restarted every 4 s. The lowest free heap since boot fell to 3244 B, the smallest largest block to 5108 B. No restart, no crash log, MQTT came back after 19 s and 13 s, and 84 kB was free afterwards. The shortage was real: at 15:58:29 the REST gate itself logged 10368 B free with a largest block of 1652 B and two requests running. The exact lowest moment is not logged, and the counter can be lower than what was ever free at one moment.

Cause as far as measured: the MQTT queue held about 42 kB. Free heap rose from 28716 to 71196 B between two samples when the gateway dropped the dead connection. The web requests came on top of that. MQTT stops queueing at 23808 B plus the packet (ADR-368). That number holds room for one REST request (14336 B), the critical line (3072 B) and one TCP buffer (6400 B). Two REST requests ran here.

Still to measure: the same web load for 110 s with a normal broker, after a fresh start, to know the share of the web pages alone.

Two options for the proposal to Robert (criterion 3), no code change before that: (a) leave it as it is; (b) raise the MQTT limit by one REST request, from 23808 to 38144 B. Price of (b): MQTT refuses messages earlier, also at moments that go well today, and ADR-368 has to be amended.

Files: OTGW-field-data/bench-76/2026-12-25/tri/3703_run3.out and tri/3703c/telnet.local.log.

2026-12-25 (otgw-bench-tester measured, otgw-heap read it), .76, 2.0.0-beta.895+ede7828: the same load for 110 s, but the broker kept reading. Three fresh starts. Lowest free heap since boot, before and after the load: 69092 to 42488 B, 70928 to 42976 B, 73500 to 16344 B. No refusals, no lost MQTT messages, no restart, no crash log; about 84 kB free 30 s later.

In start 3 the counter still stood at 40192 B after 92 s. It fell to 16344 B between 92 and 99 s, around a pause of about 1.7 s in which almost nothing reached the laptop. In those seconds the gateway also sent the group of SAT values that follows a Home Assistant restart. Likely cause: MQTT messages and web answers piled up because they could not leave. Not proven, and it is not known whether WiFi or the laptop caused the pause.

Limit: this load still had a Home Assistant restart every 4 s, so it does not show the share of the web pages alone. That was a gap in the bench request of otgw-heap. What it does show: with a broker that reads, this load took the lowest point down by 27 to 28 kB in two starts and by 57 kB in the start with the pause.

Also seen: hd_min_max_block stayed at 31732 B while the debug text showed a largest block of 16372 B at 18:10:03. The counter missed that short drop.

Criterion 1 stays open: there is no network capture next to the memory yet.

Files: OTGW-field-data/bench-76/2026-12-25/tri/3818.out and tri/3818/telnet.local.log.

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst".

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.
<!-- SECTION:NOTES:END -->
