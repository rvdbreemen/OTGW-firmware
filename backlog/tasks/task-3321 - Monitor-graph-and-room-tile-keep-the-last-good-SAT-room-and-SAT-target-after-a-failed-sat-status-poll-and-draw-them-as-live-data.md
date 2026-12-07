---
id: TASK-3321
title: >-
  Monitor graph and room tile keep the last good SAT room and SAT target after a
  failed sat/status poll and draw them as live data
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-07T13:41:09Z'
updated_date: '2026-12-07T13:44:07Z'
labels:
  - bug
  - webui
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1288000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Field capture 2026-12-07 (unit on beta.566, then 577; evidence in OTGW-field-data/_comms/ (2026-12-07 field capture 566 to 577), chart room_vs_graph_and_heap.png). FACT: the unit's SAT regulated on the thermostat the whole time (MQTT sat/room_source=auto, sat/external_temp_enable=false, sat/room_temp_source=thermostat; SATTICK room 19.36-19.48, target 19.5 between 13:15 and 14:06), while the browser Monitor graph (tooltip 14:06:45) showed SAT room 18.3 and SAT target 19.0 as flat lines for hours. Those two numbers equal the firmware values at capture start (SATTICK 09:59:50 room 18.31, target 19.0). FACT (code, origin/dev d22f868a0): src/OTGW-firmware/data/v2.js:6356-6357 fetchSatStatus does 'r.ok ? r.json() : null' and 'if (!st) return;', so on a 503 sat.room and sat.target keep their old values; v2.js:3831-3833 pushGraphSlot writes sat.target and sat.room into every 5 s live graph slot. The unit answered /api/v2/sat/status with 503 'low heap' (tester screenshot). INFER: the browser held the last good SAT values (about 10:00) and drew them as live data for hours; the time of the last 200 is not proven (no browser log). Defect is UI only, no SAT behaviour involved. Same hold exists for the room tile if it reads sat.room (v2.js:3353 roomFromSat). Not verified: what the tile showed.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A webui test reproduces it on the current v2.js: sat/status answers 200 with room_temp and target_temp, then 503; the next graph slots (pushGraphSlot) still carry the old satRoom and satTarget. Red on the old code
- [ ] #2 After a failed or non-200 sat/status poll the stale SAT room and SAT target are not drawn as live data (cleared or marked stale, the choice recorded in the plan); the same test is green
- [ ] #3 The room tile (roomFromSat, v2.js:3353) is checked for the same hold and fixed or ruled out with evidence
- [ ] #4 No SAT behaviour changes; webui tests of the suite run one file at a time and pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 14:4x (otgw-dev), CONFIRMED BY A SECOND SOURCE (coordinator 14:41, remote telemetry of the same unit, 2628 batches 09:04:47Z-13:36:54Z): rsrc=BRD (thermostat) in all ticks except 2 ticks right after a restart, no other source; SAT room 18.42 (09:05Z) to 19.49 (13:35Z), not flat; target 19.0 until 09:49Z then 19.5; outside 5.9-6.6 osrc E (R after restart); boots 145 Power on / 146 Power on 13:24:11Z / 147 and 148 Software reset 13:27:28Z and 13:28:24Z (577), crash field empty. No difference with the SATTICK of the capture (the capture's 18.31 at 08:59:50Z lies before telemetry start 09:04Z). The double Software reset looks like the safeboot pattern (a flash = 2 bootcounts): INFER.

2026-12-07 14:4x (otgw-dev): owner is otgw-webui (coordinator 14:39); firmware untouched, no SAT behaviour. I assigned @claude at creation by default: reassign to the webui agent when it picks the task up.
<!-- SECTION:NOTES:END -->
