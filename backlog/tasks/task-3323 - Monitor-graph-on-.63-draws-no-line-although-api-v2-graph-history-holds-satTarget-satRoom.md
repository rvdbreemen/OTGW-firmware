---
id: TASK-3323
title: >-
  Monitor graph on .63 draws no line although /api/v2/graph/history holds
  satTarget/satRoom
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-07T15:09:38Z'
updated_date: '2026-12-07T15:13:28Z'
labels:
  - bench-finding
  - webui
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1291000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found on the bench 2026-12-07 (TASK-3321, build 578+42a23e4, unit .63, evidence OTGW-field-data/bench-63/2026-12-07_3321_578_42a23e4/ EMPTY_GRAPH_baseline_before_block.png, graph_history_after.json). FACT: the bench browser's Monitor > Graph shows the empty default axis (10-90 C) and no line in the 1 hour window, also before the fix (577 baseline), while the unit's /api/v2/graph/history holds satTarget 19.8 and satRoom 19.6-20.0 (count 9, interval 120 s). FACT: the real v2.html and v2.js, fed that same JSON, draw satTarget, satRoom, outside and the lanes (probe and screenshot in OTGW-field-data/_comms/probe-3321-graph/), so mergeGraphHistory (v2.js:3852) is not the cause. INFER, not proven: the history request did not reach gHist in the bench browser (fetch failed or timed out, loadGraphHistory v2.js:3905 goes back to idle on any error and loads only when the tab opens), or a bench artefact (CDP block).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The network request GET /api/v2/graph/history and the console errors are captured from the same browser session that shows the empty graph (status, size, time, errors)
- [ ] #2 The cause is proven (a capture or a reproduction), not inferred; a bench artefact is ruled in or out with evidence
- [ ] #3 If it is a defect: a webui test reproduces it red on the current v2.js and green on the fix; the fix is verified on a real unit with a screenshot of the drawn line
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 16:12 otgw-bench-tester graphdiag on .63 (FACT, n=1, files OTGW-field-data/bench-63/2026-12-07_3321_578_42a23e4/graphdiag/FACTS.md, graph_history_requests.json, history_body, console_warn_error.txt, 2 screenshots): GET /api/v2/graph/history is requested once, 24 ms after the Graph tab click (not at page load, not when Monitor opens), 200, 128 ms, 707 B, count 11, satTarget 11/11 (19.8), satRoom 9/11, outside 9/11, flame/dhw/ch 11/11, flow/ret/chSet/roomSet/room/mod all null. Console: 2 errors at page load (503 device/info and sensors/labels), no exception. With simulation OFF the graph draws lines 50 s after the tab click (SAT target dotted, SAT room, outside, flame/DHW/CH lanes) with the modal 'No boiler detected / Enable simulation / Not now' on top. The earlier simulation-ON runs (r3_*.png): no line, no modal, history 564 B.

NOT established: why the simulation-ON runs drew nothing. Differences: simulation, history size (564 vs 707 B), time since reboot, a fresh browser profile, or the tab was looked at too early. Likely a smaller matter than first thought: not a defect of mergeGraphHistory (v2.js:3852; probe with the unit's own JSON draws the lines, OTGW-field-data/_comms/probe-3321-graph/). Plan: reproduce simulation ON versus OFF with tab-click timing and a request log, then the cause, then a fix with red-old/green-fix. Owner otgw-webui; started only on the coordinator's OK.

2026-12-07 16:2x otgw-webui, code reading only (v2.js at origin/dev 31c978b3e, no Chrome run). FACT: the 'No boiler detected' modal is not part of the graph. maybePromptSimulation (v2.js:9924-9933) shows it only when localStorage otgw-sim-prompted is not set, the device uses the PIC path, device/info otgwsimulation is false and nothing is connected on the bus; so its absence with simulation ON is expected, and its presence in the sim OFF run came from a fresh profile. FACT: loadGraphHistory runs only when the Graph tab opens (v2.js:2351) and a failed or unusable load returns to idle without drawing (v2.js:3926-3938). FACT: an empty default axis (10-90 C) means gHist held no temperature value at all (renderGraph); in the sim ON screenshots even the live slots carried none, so satRoom/satTarget live values were also null (they need satEnabledLive true and a fresh sat/status, pushGraphSlot v2.js:3832-3834). NOT proven which of these held in the sim ON run. Next step needs a device run: simulation ON with a request log and the value of satEnabledLive and gHist.length read from the page (javascript, one page load), tab-click timing noted.
<!-- SECTION:NOTES:END -->
