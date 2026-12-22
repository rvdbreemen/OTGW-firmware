---
id: TASK-3270
title: >-
  Re-measure .76 low-water marks with one gentle browser client (no CDP, no
  proxy) after a reboot and compare with the previous build
status: To Do
assignee: []
created_date: '2026-12-04T21:53:00Z'
updated_date: '2026-12-22T11:59:52Z'
labels:
  - heap
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1249000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source: TASK-3227 web bundle, beta.549+94d07b2 on bench unit .76 (marvin-otgw32, OTGW32, no PSRAM). After the web-UI CDP run of 2026-12-04 22:35-22:44 the bench-tester read hd_min_free_heap 27136 -> 676 and min_max_block 23540 -> 3188 in /api/v2/device/info (ws 3, timewait 10, files 1, rest_503 20, no crash, no reboot, bootcount constant). n=1, no baseline from the previous build (14c42d8 run had no heap read), a low-water mark and not a trend, measured in a multi-connection harness window (CDP Chrome with a proxy and parallel requests; TASK-3024 class). Coordinator decision 2026-12-04 22:58: push the bundle, measure quietly before the next PUBLIC beta that carries the web lane. Owner of the measurement: otgw-bench-tester. Steps: (1) note the build on .76 and the previous build's marks if a snapshot exists. (2) Reboot .76, wait 5 minutes idle. (3) Read /api/v2/device/info once (hd_min_free_heap, min_max_block, rest_503, ws, timewait, files) with curl, one request at a time. (4) Open the UI ONCE in a normal browser (one tab, no CDP, no proxy, NL/DE/EL pack of choice), open the location dialog from Settings and close it, open the Remote telemetry card, 5 minutes idle. (5) Read device/info again, same fields. (6) Repeat (2) to (5) on the previous build (e.g. the build before the web bundle) and compare. Decision line written BEFORE the run: if the marks after the quiet UI load are within the previous build's marks and above 8 KB largest block, the dip was the harness; if min_max_block falls below 4 KB with one client, open a heap task for the page load path. Explain the number: record the run count, the spread, and what limits it from the counters (ws, files, timewait), not from reading code.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The bench-tester has the .76 low-water marks after a reboot and ONE normal browser client (no CDP, no proxy), for beta.549+94d07b2 and for the previous build, with run count and spread, in the build ledger
- [ ] #2 The result is stated against the decision line written before the run (harness artefact, or a page-load heap problem with its own task)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
