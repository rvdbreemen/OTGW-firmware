---
id: TASK-3321
title: >-
  Monitor graph and room tile keep the last good SAT room and SAT target after a
  failed sat/status poll and draw them as live data
status: Done
assignee:
  - '@claude'
created_date: '2026-12-07T13:41:09Z'
updated_date: '2026-12-07T17:57:35Z'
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
- [x] #1 A webui test reproduces it on the current v2.js: sat/status answers 200 with room_temp and target_temp, then 503; the next graph slots (pushGraphSlot) still carry the old satRoom and satTarget. Red on the old code
- [x] #2 After a failed or non-200 sat/status poll the stale SAT room and SAT target are not drawn as live data (cleared or marked stale, the choice recorded in the plan); the same test is green
- [x] #3 The room tile (roomFromSat, v2.js:3353) is checked for the same hold and fixed or ruled out with evidence
- [x] #4 No SAT behaviour changes; webui tests of the suite run one file at a time and pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 14:4x (otgw-dev), CONFIRMED BY A SECOND SOURCE (coordinator 14:41, remote telemetry of the same unit, 2628 batches 09:04:47Z-13:36:54Z): rsrc=BRD (thermostat) in all ticks except 2 ticks right after a restart, no other source; SAT room 18.42 (09:05Z) to 19.49 (13:35Z), not flat; target 19.0 until 09:49Z then 19.5; outside 5.9-6.6 osrc E (R after restart); boots 145 Power on / 146 Power on 13:24:11Z / 147 and 148 Software reset 13:27:28Z and 13:28:24Z (577), crash field empty. No difference with the SATTICK of the capture (the capture's 18.31 at 08:59:50Z lies before telemetry start 09:04Z). The double Software reset looks like the safeboot pattern (a flash = 2 bootcounts): INFER.

2026-12-07 14:4x (otgw-dev): owner is otgw-webui (coordinator 14:39); firmware untouched, no SAT behaviour. I assigned @claude at creation by default: reassign to the webui agent when it picks the task up.

2026-12-07 14:5x otgw-webui, PLAN (no code change yet, gate: no build/bench/push before a coordinator slot). Root cause FACT (v2.js at d22f868a0): fetchSatStatus 6355-6357 returns early on a non-200, so sat.room/sat.target keep the last good value; pushGraphSlot 3831/3833 and roomFromSat 3353 read them with no age check. Red test: tests/webui/sat-stale-3321.test.mjs (extends the harness of graph-sat-room.test.mjs: real fetchSatStatus, pushGraphSlot, roomFromSat, roomShown against a scripted fetch and a fake clock). Run on the current v2.js: 4 tests, 2 pass (baseline 200 and one missed poll), 2 FAIL ('stale SAT room drawn as live (19.4)' after ten minutes of 503; the network-error case). Choice (recorded here): CLEAR, not mark. Add var SAT_STALE_MS = 150000 (five 30 s polls, fetchSatStatus runs every 30 s, v2.js:10628) and sat.okAt = Date.now() on every 200; one helper satFresh() = okAt && now - okAt < SAT_STALE_MS; pushGraphSlot writes satTarget/satRoom null and roomFromSat() returns false when not fresh. Why clear: the firmware's own rule (ADR-256/ADR-291) is null = gap, so a stale browser slot then looks like a firmware gap and needs no new look, legend or CSV change; marking stale would need a new visual state (a question to Robert). A 503 'low heap' answer is not data about the room, so the thermostat room (MsgID 24) is the honest fallback on the tile. Not changed: sat.roomLost (set by the SAT page poll, v2.js:8226), the dial base at 6439 and satSet at 3435 read sat.target as a control default, not as live data: checking them against the same helper is part of AC3, ruled out or fixed with evidence in the Final Summary. Risk: a unit that answers 200 only rarely (low heap for hours) now shows gaps in the SAT lines instead of a flat wrong line; that is the intended outcome.

2026-12-07 16:05 BENCH (otgw-bench-tester, .63, 578+42a23e4, evidence OTGW-field-data/bench-63/2026-12-07_3321_578_42a23e4/ ui_log*.txt, r3_*.png, sat_status_responses*.txt), 3 runs identical: room tile with sat/status blocked (CDP block) and SAT sim on shows 'ROOM - SAT 19.x' until +120 s, from +150 s shows the dash with tag ROOM (fallback to MsgID 24, none on the bench), after unblocking the SAT value is back within 45 s. Graph NOT proven on the device: the bench unit draws no line at all, also not in the baseline (history 564 B, no boiler). The graph evidence is the host test sat-stale-3321 (red on the old v2.js 2 of 4, green on the fix 4 of 4).

NOT verified: the drawn graph line on a real device; webui suite sweep of the remaining 126 files still to run (2 of 128 run green so far, a11y-structure and about-cards-typography); the room-tile fallback value of a unit that reports MsgID 24 (the bench unit has none).

2026-12-07 18:55 SWEEP RESULT (otgw-webui, tests/webui one file per run, BelowNormal): the 22 related files (SAT/graph symbols) 22 green after the two stubs; the other 128 files: 123 PASS, 5 FAIL, 0 not run, 0 Chrome-slot time-outs. The 5 reds, compared with the no-fix commit b7ab0c330 (v2.js identical to origin/dev 821ddf770) and with origin/dev 51e28326e: sat-hot-water-one-card, sat-one-margin-3151, sat-target-not-in-settings, v2-undefined-names are RED ALSO on both baselines (not caused by this fix; causes seen: 'SAT_L2 / SAT_L3 not found', a regexp on the Curve group, missing npm module acorn in tests/webui); adv-pic-tab-hidden-without-pic failed once under sweep load (40 s) and passes on both baselines and 2 of 2 reruns on the fix branch (flaky under load, not caused by the fix). No new failure caused by TASK-3321.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Cause (FACT, v2.js at d22f868a0): fetchSatStatus returned early on a non-200, so sat.room and sat.target kept the last good value; pushGraphSlot, roomFromSat, the setpoint line (satSet) and the dial base read them with no age check. Fix (commit 42a23e436, beta.577 to beta.578): sat.okAt = time of the last 200; satFresh() = okAt set and younger than SAT_STALE_MS (150000, five 30 s polls); every reader goes through it. Graph slots carry null (a gap, as the firmware writes), the room tile falls back to MsgID 24.

AC1 red on old code: tests/webui/sat-stale-3321.test.mjs runs the real fetchSatStatus, pushGraphSlot, roomFromSat, roomShown against a scripted fetch and a fake clock. With OTGW_V2_JS=origin/dev v2.js: 4 tests, 2 FAIL ('stale SAT room drawn as live (19.4)'); on the fix 4 of 4 pass.
AC2: same test green; slots carry null after 150 s without a 200.
AC3 tile: bench .63, build 578+42a23e4, bench-tester, 3 runs identical: sat/status blocked, tile 'ROOM - SAT 19.x' until +120 s, from +150 s a dash with tag ROOM, back within 45 s after unblocking (OTGW-field-data/bench-63/2026-12-07_3321_578_42a23e4/). Dial base and satSet go through satFresh() as well.
AC4: no SAT behaviour change (v2.js only). python evaluate.py --quick: 104 passed, 0 failed. tests/webui one file per run: the 22 related files green (graph-sat-room and graph-sat-target needed a satFresh stub, green on new and old v2.js); the other 128 files 123 PASS, 5 FAIL, of which 4 are red on the no-fix commit b7ab0c330 and on origin/dev 51e28326e too and 1 (adv-pic-tab-hidden-without-pic) is flaky under load (passes on both baselines and 2 of 2 reruns on the fix). No new failure caused by this fix.

NOT verified: the drawn graph line on a real device (the bench unit drew no line in the simulation-ON runs, also before the fix; tracked as TASK-3323; graph proof is the host test plus a page probe with the unit's own history JSON, OTGW-field-data/_comms/probe-3321-graph/); the tile fallback value on a unit that reports MsgID 24 (the bench unit has none); the 4 baseline-red files stay red (not this task).
<!-- SECTION:FINAL_SUMMARY:END -->
