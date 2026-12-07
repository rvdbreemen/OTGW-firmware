---
id: TASK-3323
title: >-
  Monitor graph on .63 draws no line although /api/v2/graph/history holds
  satTarget/satRoom
status: In Progress
assignee:
  - '@otgw-ux-designer'
created_date: '2026-12-07T15:09:38Z'
updated_date: '2026-12-07T21:28:21Z'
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

2026-12-07 21:1x otgw-ux-designer takes TASK-3323 on the coordinator's OK (21:04); the @claude assignee was an old label. otgw-webui had done code reading only (notes above), no Chrome run. Plan: offline reproduction in the Chrome harness with a synthetic graph/history incl. satTarget/satRoom (static UI, no device load), red/green if a UI defect shows; AC1 (capture on .63 from the same session) stays for the bench-tester after 00:15; I do not touch the device. If the cause is in the firmware history shape (ADR-193/256/291) I report it without changing src.

2026-12-07 21:3x otgw-ux-designer, offline reproduction and fix (no device touched; AC1 and AC2 stay OPEN, AC3 stays open for its device half). FINDING (reproduced in headless Chrome, real v2.html/v2.js/v2.css, fake device with a synthetic history shaped like the bench JSON, origin/dev 2c8b8f497): loadGraphHistory runs once when the Graph tab opens. When GET /api/v2/graph/history answers 503 three times in a row, fetchWithRetry (3 tries, 0.4 s + 0.8 s) returns the third 503, the load throws, gHistState goes back to idle and nothing asks again until the tab is reopened: the temperature axis stays on the empty default (90 C top) for 35 s and longer although the device holds the history. Probe results (axis top 20 C = drawn, 90 C = empty): 1x503 drawn, 2x503 drawn, 3x503 EMPTY, 4x503 EMPTY, 404 empty by design, connection resets survived (Chrome retries a reset GET itself). NOT PROVEN for the .63 runs: the sim-ON bench runs never logged the status of the history request, so this is a proven UI failure mode that matches the symptom (the page load on .63 already got 503 on device/info and sensors/labels), not the proven cause on .63. The sim-OFF run drew lines at 20 s (graph_20s_after_tab.png already shows them), so 'tab looked at too early' does not explain the sim-ON screenshots r3_p1 (16:00:45) and r3_p3 (16:04:39, 4 min later, page open all along): both show the empty axis. FIX (v2.js only, no firmware, no REST shape change): a load that fails (503 x3, network error, timeout) is asked again by itself while the Graph tab is shown, after 4, 8, 16, 30 and 30 s, at most 5 times; the retry starts only from idle, so there is never a second request in flight (rest_max_inflight and ADR-300 hold); opening the tab resets the count; a 404 and an empty valid answer are not retried. TEST tests/webui/graph-history-retry-3323.test.mjs (A 1x503 drawn, B 3x503 then 200 drawn by itself, C 404 once, D 503 for ever bounded, E empty history once): old v2.js 3 pass 2 fail (B stays empty, D never retries: 3 requests in 60 s), fix 5 pass 0 fail (B drawn after 4 requests at 2.1/2.6/3.4/7.4 s, D 12 requests in 60 s = 4 attempts at 1.7/7.0/16.2/33.5 s then the 5th later, never parallel). Regression, one file per call, all green: graph-7day-window 5/5, graph-history-merge 21/21, graph-legend-dashed 2/2, graph-room-dropout 1/1, graph-sat-room 4/4, graph-sat-target 5/5, graph-tick-labels-phone 7/7, room-label-sat-source 6/6. Screenshots (synthetic, 1400 px): OTGW-field-data/ux-3323-2026-12-07/before and /after (graph-B, graph-D). NOT done: real unit (AC1/AC2 need the bench-tester after 00:15: GET /api/v2/graph/history status, size, time and console errors with simulation ON in the same session, plus gHist.length and satEnabledLive read from the page; AC3 device half: screenshot of the drawn line after a build with this fix), a build, a push. Needs a bump (v2.js is a firmware path); local commit only, no push without a bench run.

2026-12-07 22:3x otgw-ux-designer, after the architect's review (positive, three small points) and a RERUN of the test as one file per call, Chrome 0 started by me, same worktree wt-ux-3323: FIX tests/webui/graph-history-retry-3323.test.mjs: tests 5, pass 5, fail 0 (A 2 requests drawn; B 4 requests at 1.9/2.4/3.2/7.2 s drawn; C 1 request; D 12 requests in 60 s = 4 attempts at 1.8/7.1/16.3/33.6 s; E 1 request). OLD v2.js (HEAD~1 copied into a temp data dir, OTGW_DATA_DIR): tests 5, pass 3, fail 2: B FAIL (3 requests at 1.4/1.8/2.6 s, axis stays 90 C, never asked again), D FAIL (3 requests in 60 s), A C E pass; screenshots before/ and after/ in OTGW-field-data/ux-3323-2026-12-07 are from the first run on the same code. Review points: (a) the comment at v2.js:3906-3908 now says what the catch really sees: 503 x3, a network error, a timeout, a body that is not JSON, an error while merging; an unusable but valid answer goes to idle without a retry. (b) KNOWN LIMITATION: no jitter in the 4/8/16/30/30 s schedule; only relevant if many pages start at the same moment (for example after a device restart); not checked whether pages then reload themselves. (c) the exploration leftover zz-explore3323.mjs is deleted from the tree (copy in OTGW-field-data/ux-3323-2026-12-07/), not committed.
<!-- SECTION:NOTES:END -->
