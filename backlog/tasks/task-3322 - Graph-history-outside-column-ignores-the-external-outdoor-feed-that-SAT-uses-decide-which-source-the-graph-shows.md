---
id: TASK-3322
title: >-
  Graph history outside column ignores the external outdoor feed that SAT uses:
  decide which source the graph shows
status: To Do
assignee: []
created_date: '2026-12-07T13:42:50Z'
updated_date: '2026-12-22T12:01:42Z'
labels:
  - question
  - needs-maintainer-ok
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1290000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Field capture 2026-12-07 (evidence in OTGW-field-data/_comms/ (2026-12-07 field capture 566 to 577), chart room_vs_graph_and_heap.png). FACT (code, origin/dev d22f868a0): src/OTGW-firmware/graphHistoryStuff.ino:76-81 fills the device-history outside column from the weather API when fresh, else from MsgID 27 (graphHistSeen(27)); it does not take the external outdoor temperature feed that SAT uses first (SATcontrol.ino:2979, _sat_outsideSrc 'E'). FACT (capture): the unit had SAT outside values the whole time (MQTT sat/outside_temp 5.8-6.6; SATTICK out= with osrc R, W, then E from 10:02 until 14:25), yet the Monitor graph tooltip on beta.566 showed outside as a dash until about 14:08, and the device history outside column is empty at 14:28-14:30 on 577 (graph-history-24h csv). INFER: the graph does not see the external-fed value; not proven when and why the purple line appeared at 14:08. QUESTION for Robert (and Sergeant D only if it touches SAT's source order): should the history and graph outside column follow SAT's outside source order (register entries 139 and 330/331 govern SAT's own order: external first for its valid hour, gateway MsgID 27 counts), or stay on 'weather API else MsgID 27'? Register checked by grep for outside with graph/history/monitor: no entry names the graph column rule; entries 57/126/139/330/331 are about SAT's order only, so there is no conflict, but no decision either. No code until decided.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Robert (and Sergeant D if SAT's order is touched) decides which source the Monitor graph and the device history outside column show; the decision is recorded with his words verbatim
- [ ] #2 If changed: a host test fails on the current rule (external feed present, weather stale, MsgID 27 absent: column empty) and passes on the fix; if kept: the reason is recorded
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 14:4x (otgw-dev), CONFIRMED BY A SECOND SOURCE (coordinator 14:41, remote telemetry of the same unit, 2628 batches 09:04:47Z-13:36:54Z): rsrc=BRD (thermostat) in all ticks except 2 ticks right after a restart, no other source; SAT room 18.42 (09:05Z) to 19.49 (13:35Z), not flat; target 19.0 until 09:49Z then 19.5; outside 5.9-6.6 osrc E (R after restart); boots 145 Power on / 146 Power on 13:24:11Z / 147 and 148 Software reset 13:27:28Z and 13:28:24Z (577), crash field empty. No difference with the SATTICK of the capture (the capture's 18.31 at 08:59:50Z lies before telemetry start 09:04Z). The double Software reset looks like the safeboot pattern (a flash = 2 bootcounts): INFER.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
