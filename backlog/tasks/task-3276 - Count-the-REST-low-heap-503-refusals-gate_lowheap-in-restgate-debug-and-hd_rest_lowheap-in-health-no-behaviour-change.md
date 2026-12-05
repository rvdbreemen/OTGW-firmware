---
id: TASK-3276
title: >-
  Count the REST low-heap 503 refusals: gate_lowheap in restgate debug and
  hd_rest_lowheap in health (no behaviour change)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-05T04:54:00Z'
labels:
  - rest
milestone: 2.0.0
dependencies: []
ordinal: 1256000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench 2026-12-05 (build 557+c4461e3): the page saw 25 of 27 refusals in one run that iRest503Count, gate_* and health did not count. sendApiBusy(F(low heap)) at 7 sites (restAPI.ino x5, SATcontrol.ino, graphHistoryStuff.ino) refuses on a per-handler floor (maxblock < 8192), not on the ADR-300 admission rule (maxblock 8192 AND freeheap 22528). Add one counted reason through one helper; no change to which requests are refused.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test calling the real helper shows the counter rises per low-heap refusal; red on the code before
- [ ] #2 hd_rest_lowheap in health debug block, gate_lowheap in /api/v2/debug/restgate and the restgate telnet line (prerelease)
- [ ] #3 evaluate --quick no new FAIL; no change to which requests are refused
<!-- AC:END -->
