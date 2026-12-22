---
id: TASK-3482
title: >-
  Review the field test results: close every waived or field-only proof of the
  2.0.0 In Progress cleanup
status: To Do
assignee:
  - coordinator
created_date: '2026-12-16T20:08:45Z'
updated_date: '2026-12-22T06:12:59Z'
labels:
  - field-test
  - review
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1392000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The 2026-12-16 In Progress cleanup closes or parks tasks whose last proof needs hardware or conditions the bench does not have (a heat pump, a boiler fault, a wired OTGW32 with W5500, a fitted bypass relay, a 1.x ESP8266 unit, real tester conditions). Those proofs are waived with a recorded risk, or stay open as field-only proof. This task is the place where the field tells us whether the risk happened; it does not repeat bench work. Field sources: tester captures (capture-mqtt-debug, capture-otgw, hourly long-run folders) and their analysis; remote telemetry of field units (dl-remote-telemetry skill, top 3 charts) and the daily report; Discord and GitHub reports, health JSON counters, boot reasons and reset counts. Source: the coordinator's plan of 2026-12-16 section 4 (Robert said go); the rows are in the notes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A table in the task notes lists every row with: the waived or field-only proof, the signal that would show it in field data, the data source, the window checked, the result.
- [ ] #2 After each public beta the coordinator (or otgw-docs on his request) pulls the field data of that beta (captures, remote telemetry, reports) and updates the table; date, build and window are recorded per row.
- [ ] #3 Before the stable (/release-2x) every row has a result. Exit rule: each waived proof is either confirmed by field data (the row says so with the data reference) or becomes a bug task (reproducer from the capture, milestone chosen by Robert). A row with no field data after the stable window is reported to Robert as no evidence, not as passed.
- [ ] #4 Each new bug task links back to the waived AC and to the build ledger line of the build that showed it.
- [ ] #5 The ledger line of each reviewed build in OTGW-field-data/_builds/<build>.md names the review-task result (a result without a ledger line is not evidence).
- [ ] #6 TASK-3182 is closed by reference to this task once the table exists.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Cadence: after each public beta (at most one per 3 hours, published between 07:00 and 22:00, per CLAUDE.md) and once more before the stable. Source of the rows: plan_inprogress.md sections 3 and 4 of 2026-12-16, texts of the ACs are in the task files. Rows, part 1: TASK-3450 AC4 relay half and AC2 bench half (bypass relay energised on a fitted OTGW32, polarity; Robert's waiver sentence PENDING, not yet recorded); TASK-3440 AC6 (0 STUCK_OFF publishes at the PWM ON start over 50 h or more on a unit with a real boiler; Robert chose 'Sluiten met waiver' but his own waiver sentence is PENDING, TASK-3440 is not closed until the coordinator supplies it); TASK-3036 AC2 (ID25 Data-Invalid hand-back on a real boiler; follow-up TASK-3409); TASK-3363 AC1 (root cause of the 8 lost records, needs the PocketBase request log; sentence PENDING) and AC4 (lost counter and contiguous seq after a collection-point outage); TASK-3369 AC6 (full serial test run; sentence PENDING).

Rows, part 2: TASK-3339 AC5 and the W5500 and link-without-DHCP parts of AC6 and the hardware half of AC9: waived, Robert's own sentence recorded in the TASK-3339 notes (2026-12-16 20:57 as relayed): "Kabel-eerst, ja, leuk, maar we hebben zelf geen bench unit met kabel. DUS push het, en vraag aan tester met kabel om test validaties." The field signal is a cabled OTGW32 (berserker_031) reading the validation checklist after the beta that carries the change; TASK-3411 (W5500 bench) is the follow-up carrier, now milestone 2.0.0. TASK-3413 AC3, AC4, AC5 (no raw fallback AP name in field recorder data; cleanup of stored lines); TASK-3359 AC5 (field records after the delta clamp decode with no wrapped delta); TASK-3345 AC13 (SAT Settings rail on a real phone); TASK-3336 AC8 Classic half (frost guard hand-back on a real Classic).

Rows, part 3: TASK-3116 AC1, AC4, AC6 (1.x flash tools against a 2.x release; ESP8266 untouched); TASK-3032 AC1 (thermostat preset selects the preset on MQTT sat/preset and HA climate); TASK-3112 AC3 (band pause at maximum duty is not a heating failure); TASK-3106 AC2 (coefficient comparison with the beta.451 capture, carried by TASK-3239); TASK-3422 (heat pump behaviour of the minimum-burn wait, 180 s versus 600 s, host-test only today); TASK-3151.4 AC1 hardware part (MsgID 3 veto removal, kept ON time, hot-water pause, cold cut-off delay; if waived); TASK-3311 (end-of-cycle verdict during a heating-off cutoff on a real boiler; the edge reading is Robert's, Sergeant D has not answered Q-VERDICT1b). Rows marked PENDING stay out of the exit table until Robert's own sentence is recorded in the task they belong to.

Row T4 (wired-first field validation): TASK-3339 (boot order), TASK-3485 (wire supervisor, cable behaviour: loss over 5 s, three events in 30 s, return after 30 s, portal when no WiFi is stored) and TASK-3486 (setup button) are waived on the cable bench by Robert (his sentence is in the TASK-3339 notes). Signal in field data: the telnet decision lines named in the tester checklist from a cabled OTGW32 (berserker_031); window: the beta that carries the change.

Row added 2026-12-16 (Robert's decision 'Alleen papierwerk', interactive 21:30, via the coordinator): TASK-3151.4 AC1 hardware half: MsgID 3 veto removal, kept ON time, hot-water pause and cold cut-off delay on a real boiler or the simulator; signal: SAT debug lines of PWM start, stop and the hot-water pause in a field capture of a PWM-mode unit; window: the beta that carries it. Decision of the same time on TASK-3182: W6 and W7 not built, TASK-3182 closes by reference to this task once the table exists (AC6).

Row added 2026-12-16 (Robert's decision 'Naar TASK-3482', interactive 21:44): TASK-3413 AC4: rerun of TASK-3010 AC5 on a download from the build that carries the AP-name fix; signal: the field scan with its scanner shows 0 raw fallback AP names besides the other patterns; window: the beta that carries the fix. TASK-3413 AC5 (cleanup of stored AP-name lines) follows after this row is green. Related rule of the same day (interactive 21:40, no validation run over 60 minutes): the architect's scan of ACs that assume a longer run was sent to the coordinator (TASK-1740 AC1 and AC7, TASK-3215 AC4, TASK-3239 AC3); those rows are added only when the coordinator orders it.

Field rows from the order of 2026-12-16, interactive 21:55 (Robert: "Ik wil niet dat je 24uur soaks doet, dat doen de testers voor mij, met remote telemetry."). Each row: signal, window, decision line. F1 (TASK-1740 AC1 and AC7): signal = telemetry of testers units on the release candidate beta show zero REST 503 and no restart, largest free block >= 8192 B (health and free heap series); window = 24 h per unit on the beta that carries the candidate; decision line = a restart, a REST 503 or a block under 8192 B in the window blocks the stable, else the AC is satisfied by this row.

F3 (TASK-3215 AC4): signal = internal heap minimum and largest block from telemetry of PSRAM units on a build with the hook against one without; window = at least 2 h per arm; decision line = the hook arm is not worse than the no-hook arm by more than the noise seen between two no-hook windows (state both numbers). F4 (TASK-3239 AC3): signal = the 5 day capture of a self-tune unit with at least one sized step and the next 12 counted hours analysed, double steps counted (a second step in the same direction within 24 counted hours); window = 5 days; decision line = the count of double steps is reported; a count above zero opens a task (no threshold decided yet: Robert or Sergeant D must set it). F2 is reserved for TASK-3413 AC4 (row of 21:44).

Row F-3440 extended (standing permission of 2026-12-16): signal = count of STUCK_OFF publishes at the start of a PWM ON phase with successful ignition in remote telemetry of PWM units on a build with the fix; window = 50 hours or more (Robert 21:08: "het veldbewijs van 50 uur"); units = one or more; decision line = count 0 and the phase count reported; any STUCK_OFF fails the AC; who checks: otgw-poc-dev daily. Row TASK-3413 AC4 extended: signal = scanner of TASK-3010 AC5 on the daily pulls; threshold 0 raw fallback AP names over at least 3 daily pulls containing at least 1 unit that started the fallback AP; who checks: otgw-poc-dev daily.

2026-12-16 otgw-architect, two PROPOSED rows from the TASK-3217 bench map (coordinator order; Robert's delegation of 22:33; not decided by Robert). Row F-3217: pause and resume with unsent records on real units without a bench outage. Signal: per unit and per day of the daily pull, the minute records stored at the collection point in the stretch after an upload failure episode (failed counter rises, last_status 5xx, as in the cluster of 2026-12-16 in the bench and field table) against the minutes of that stretch. Window: at least 3 daily pulls on a beta that carries the ring commit, containing at least 1 unit with an episode of 5 minutes or more. Decision line: 0 missing minutes except those the unit counts itself (evicted, dropped, refused_lost in health remote_telemetry); any other missing minute fails and goes to otgw-dev. Limits: it covers pause and resume only through failures that happen on their own, not the maintainer's remote stop (TASK-3213 part B); poc-dev says whether the pull carries those counters or health must be read.

Row F-lostcut (open observation of TASK-3217, no AC, no decision line): signal: health remote_telemetry.lost_cut per unit per day (a counter since boot, so read the delta per boot); window: 3 daily pulls; report only. A threshold would be invented: the counter counts cut items inside records (a long event text, MQTT value or body), not lost records. Cause per site NOT established (five cut sites in RemoteTelemetryDevice.h at 6df95251a); a debug print of the site is a separate task and is not proposed now.

2026-12-18 otgw-architect, on the coordinator's order. Robert, interactive 11:42 via BlueFlame: "Ja, splitsen (Recommended)". Rows F1 and F3 are now each the own field AC of their task: F1 is AC10 of TASK-1740 (split from its AC1 and AC7), F3 is AC7 of TASK-3215 (split from its AC4). The bench ACs of those tasks run at most 60 minutes. Signal, window and decision line of F1 and F3 are unchanged (notes of 2026-12-16).

Field rows from the waivers of 2026-12-22 (Robert, interactive 02:11, relayed by the coordinator: no network cable for the bench OTGW32, the proof depends on a tester). Source for all three: one /api/v2/device/info per boot of a wired OTGW32 on beta.706 or newer; window: until the stable. Row TASK-3629 AC1 and AC2: stored but unreachable WiFi, cable in, power cycle; confirmed when eth_current_dns is the DHCP server and NTP synced, refuted when it stays 0.0.0.0. Row TASK-3630 AC2: a boot where the AP fallback really started (boot log line needed); confirmed when device/info does not report AP Mode. Row TASK-3641 AC4: 10 reboots in a row; confirmed when eth_current_dns is set on all 10, with eth_begins 1, and eth_dns_renews and eth_dns_lost_at_switch noted per boot. Results: none yet.

2026-12-22 otgw-dev, reading rule for row F-3217 (coordinator's order): take evicted, dropped and refused_lost from the health JSON of the unit, never from the lost counts inside the records. Those are too low after a long outage (TASK-3700), and a correct unit would then fail the row.
<!-- SECTION:NOTES:END -->
