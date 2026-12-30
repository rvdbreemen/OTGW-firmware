---
id: TASK-3024
title: >-
  Heap low-water under a /ws stall plus REST load: hd_min_free_heap 116-524 B
  and 503 low-heap on sat/status
status: To Do
assignee: []
created_date: '2026-11-21T19:51:00Z'
updated_date: '2026-12-30T13:52:00Z'
labels:
  - heap
  - websocket
  - rest
milestone: m-4
dependencies: []
priority: high
ordinal: 1138000
field_updated_at:
  content: '2026-12-29T19:43:37.399Z'
workflow_history:
  - at: '2026-12-28T19:28:39Z'
    checked: {ac: [1, 2, 3, 4, 5, 6]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Seen twice on .61 (OTGW32, no PSRAM): (1) beta.413+da42aca: hd_min_free_heap 144 B / max_block 500 already at uptime 0:55 (before the capture), 116 B later (capture e2e 21 Nov, OTGW-field-data/bench-otgw32/2026-11-21_task3006-capture-1c16a65/). (2) TASK-3017 bench beta.416+0bac665: hd_min_free_heap 740 -> 524 B with a stalled /ws reader, a browser page and a WEB CONN CAP 503 at 20:44:16 ('5 connections hold TX (0 ws, cap 4)'); a sat/status request got 503 'low heap' (OTGW-field-data/bench-otgw32/2026-11-21_task3017-0bac665/). logHeapStats around the 3017 stall showed ~47 KB free, so the dips are short, deep and unexplained; hd_min is a monotone watermark, not a trend. Candidates to measure, not conclusions: the per-client WS queue (32 shared buffers per stalled client), chunked REST responses held by connections at the ADR-188 TX cap, MQTT outbox bursts (ADR-266 work).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Reproduction plan executed: 09's load recipe (a stalled /ws reader + a browser page + REST polling at the TX cap) on .61 with a heap capture (hd_min_free_heap, max block, per-event deltas) that reproduces a dip below 2 KB, or shows it does not reproduce
- [x] #2 The consumer that takes the heap at the dip is named from the capture (allocation site or subsystem), with evidence
- [x] #3 A fix or a bounded limit keeps hd_min_free_heap above an agreed floor under the same load (floor decided with Robert), red/green on the reproduction
- [x] #4 Host test calls the real catcher code (wrapper + ring, not a re-implementation): a wrapped handler that lowers the allocator watermark is attributed (path id, step size), a handler that does not is not, two overlapping handlers mark the step shared; the test fails on origin/dev before the catcher and passes on it
- [x] #5 The wrappers and the ring allocate nothing (static storage, no String, no heap call; ADR-053, ADR-180), shown by the host test or a grep gate, and the static DRAM delta is measured from the build output of the old and the new esp32-combo build and reported in bytes (budget from the 2026-11-28 plan: ring under 200 B)
- [x] #6 Bench on .76 by otgw-bench-tester (prerelease build with the catcher): after a new hd_min step, device/info hd_dipsrc_* names the handler or path for that step and the latest-8 ring plus the lowest entry are readable; evidence in OTGW-field-data
- [ ] #7 Fix or agreed floor: under the load recipe (stalled /ws reader + browser page + REST polling at the TX cap) on .61 the lowest free heap stays above the floor agreed with Robert, red/green on the same reproduction.
- [ ] #8 Name the consumer that takes the heap at the dip (allocation site or subsystem) from the capture, with evidence; host test on the real catcher code and bench on .76 with the catcher.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-22 timeline from the TASK-3017 AC3 run (.61, beta.417, info poller 30 s): hd_min_free_heap 4788 after boot -> 2264 (21:55:33, CRITICAL 1) -> 1236 -> 1028 (WiFi drop 21:59) -> 548 -> 200 (22:02:33) -> 192 -> 172 (23:59); CRITICAL entered 10x in 3 h while freeheap read 31-46 KB every 30 s (short deep dips). The dip snapshot (hd_dip_*): free 2404, maxblk 788, ws 0, rest 0, files 0, tx 0, mqtt queue 0, mqtt tx 558 B, 5 TIME_WAIT pcbs: the snapshot names no consumer. The first CRITICAL is at 21:55, before the WiFi drop. The dips trigger the /ws stall of TASK-3017.

2026-11-22: child TASK-3025 (ADR-107 action 1 aborts the /ws TCP instead of a WS close). TASK-3017 bench (4846f20): hd_min_free_heap 784 -> 304 during the A/B/C/D runs; ADR-107 recovery ran at 02:13:24 and 02:38:27 (before=2252), the second closed the healthy client D.

2026-11-22 045e1fd bench: ADR-107 heap recovery fired at 03:21 (before=4180) and 04:08 (before=2868, delta 0) with one or two /ws clients: the dips also occur at low load. Next after TASK-3017 lands, with TASK-3025.

2026-11-28 otgw-dev analysis (full text: OTGW-field-data/_comms/task3024_dip_analysis_and_plan_2026-11-28.md). FACT: .76 (OT-Direct, no PSRAM) dips are transients shorter than the telnet log-line spacing: lowest logged heap 30,248 B in 116,599 lines while hd_min_free_heap fell 15,644 -> 1,552 (21:25:06-21:26:07, critical 1, snapshot free 2972, maxblk 9716, active pcbs 6->2), more warning entries until 21:29 and min 1,548 by 21:36; earlier beta.496 dips 4,080 (19:07) and 624 (19:49), beta.474 2,852. No timer with a ~41.7 min period exists in the tree. The only non-routine line at the 21:26 dip is one GET / (217 KB gz page), but the file response is streamed (512 B file buffer, ADR-216 2-segment send queue, ADR-188 gate) and hd_ack_low_hits/min did not move, so the file itself is not the allocator; a browser load also opens /ws and unlogged REST calls. Dips also occur on idle soaks (not only under sim load); n=1 per condition. UNKNOWN: the allocating site; idle vs sim rate. PLAN (coordinator approved 22:25, build AFTER beta.503 is tagged, own task): prerelease dip catcher with attribution = allocator low-water mark before/after web request, MQTT publish, weather fetch and 60 s task, ring under 200 B, additive hd_dipsrc_* in device/info; one build, one ~2 h sim window on .76 with the T-key dump after a dip via the bench-tester. Pace-MQTT-by-max-block and light-first-page-load stay candidates only until the catcher names the site; no speculative fix. Flip release needs the boot-heap comparison flip vs beta.503 on .76 (flip image +2,376 B static RAM).

2026-11-28 22:47 otgw-dev, new data from the bench-tester (reported by the coordinator): .76 free heap fell to 524 B (lowest so far, no restart) at 22:44:06-08, right after his burst of THREE settings POSTs within 1.5 s (satsimulation=false, sattargettemp, satsimheatrate) plus a debug-flag POST; single hand-set POSTs earlier did not do it. REPRODUCIBLE TRIGGER CANDIDATE (not proven; one event). Code facts (read in 5ec6ca284): POST /api/v2/settings -> postSettings (restAPI.ino:4611) -> updateSetting() per field; updateSetting schedules a 2 s debounce timer for the settings.ini flush, so three POSTs in 1.5 s give ONE deferred flush about 2 s after the last POST: the dip at 22:44:06-08 fits that timing (READING). The flush = writeSettings (settingStuff.ino:291: LittleFS temp file + rename, the loop task) and the per-setting side effects (SAT state change, MQTT publish of the changed settings and of SAT state). Candidate allocating sites to instrument in the dip catcher: (1) postSettings/updateSetting on async_tcp, (2) the deferred writeSettings flush on the loop task, (3) the SAT state/MQTT publish burst after satsimulation/sattargettemp/satsimheatrate change. The bench-tester repeats the same 3 POSTs once on idle .76 at the window end and reads hd_min before/after: that is the cheap A/B before any build. Still no speculative fix.

otgw-architect 2026-11-29 07:1x, dip-catcher design (docs only, no code): attribute each heap-watermark step to the wrapped REST/WS/webfile/MQTT handler during which platformMinFreeHeap() dropped (entry vs exit read); ring of 8 latest steps plus the lowest (uptime, path id, task name, step, free, maxblock, in-flight); hook allocation failures (size, task); mark a step shared when 2 wrapped paths overlap. Faster sampling not needed. Note: sampleHeapDip (helperStuff.ino:692) keeps the lowest loop-seen value, not the first. Full note: OTGW-field-data/_comms/task3024_dip_catcher_design_2026-11-29.md

otgw-architect 2026-11-29 07:1x, plan after coordinator 07:14 (relayed by the coordinator; not seen by otgw-architect: the soak facts). Wrapped paths: REST handlers incl. postSettings/updateSetting (async_tcp), /ws send, webfile, MQTT loop and publish bursts, the deferred writeSettings flush and the weather fetch and 60 s task named in the 2026-11-28 plan. Each wrapper reads platformMinFreeHeap() at entry and exit; a drop is recorded with uptime, path id, task name (pcTaskGetName), step, free, maxblock, in-flight count. Ring: 8 latest steps plus the lowest, prerelease builds only (like tcpRing). Alloc-failure hook: size and task. Step flagged shared when 2 wrapped paths overlap. Owner: otgw-dev implements after the beta.504 candidate is on origin/dev (no base move now); otgw-architect second-reads the diff. ADR: not needed while the catcher is prerelease-only diagnostics in the existing heapdiag pattern (TASK-934/1673, tcpRing) with additive hd_ fields; an ADR is needed if it is to ship in release builds.

2026-12-02 07:20 bench-tester, .76 data point (OTGW32 bench unit, 2.0.0-beta.503+a45fb21, no PSRAM; a bench-unit finding, not a field one). Passive read, no REST on the unit: hd_min_free_heap 492 (was 528 on 29 Nov; threshold 524), hd_enter low/warn/crit 6/11/2, bootcount 1265 unchanged, uptime 3d08h, mqttconnected true.

Where it shows: logger witness_76b (NAS /volume1/docker/otgw-bench/runs/witness_76b/info.jsonl). Line 1, 2026-12-02 06:03:53: low/warn/crit 6/10/2, hd_min 492 (the logger was just started, so the minimum was already set). Line 23, 2026-12-02 06:26:16: warn 10 -> 11, hd_min stays 492. Last read 07:19:11 unchanged. The previous logger witness_76 ended 2026-11-29 19:15:58 (hd_min 528 at 08:06 that day), so the new minimum fell in the unobserved gap 29 Nov 19:16 to 2 Dec 06:03; the warn increment at 06:26 is one tier entry inside the observed window. Cause still unproven; hd_dip_* snapshot not read.

2026-12-07 11:3x (otgw-dev): extra datum from the .63 broker-restart run (574+46af8c8, bench-63/2026-12-07_3259_574_46af8c8/restart_log.txt): the unit idles at maxfreeblock 7668 and 10228 alternately (7668 at 11:14:07 before the test, 10228 at 11:14:31-11:14:52, ledger soak lines: 7668 at T+1 min then 10228 at every later read) while hd_min_max_block stayed 8692 until the refill, so the watermark sampler does not catch every dip: a block of 7668 is a normal idle state of this PSRAM unit, below the 8192 REST admission block (ADR-300). Heap lows during a broker refill: min freeheap 17828 and hd_min_free_heap 12472 -> 12212 happened at connect/OT retained/discovery drip, before any SAT echo topic.

2026-12-11 otgw-docs. Field data from otgw-poc-dev's daily report of 2026-12-11, not re-measured by the coordinator or by otgw-docs (local: OTGW-field-data/remote-telemetry/daily_2026-12-11/INDEX.md; unit folders 3sbc, wenu and rexa, each with report.md). (1) 3sbc, build 584 (d4c9b7a): min_free_heap 2004 B first on the health line of 10 Dec 23:44:02 CET at uptime 611 s; the line before, at uptime 551 s, had 4072 B. Free heap on those two lines is 28,260 B and 28,516 B and the largest block is constant at 12,788 B; the report finds no debug line printed with a free heap under 12,000 B and no REST event between the two health lines. (2) wenu (OTGW32, local only, not archived; neither bench unit): min_free_heap falls to 216 B while free heap on every health line is 19,284 B or more and the largest block 8,692 B or more. (3) rexa: min_free_heap 2160 B on the health line at uptime 75 s after a boot (10 Dec 22:17:14 CET). Reading, ours: dips that show only in min_free_heap, on units other than the bench units; the reports give no cause. No AC ticked.

2.0.0 gate 2026-12-28 (otgw-docs): To Do, 0 of 6 ACs. The CHANGELOG names TASK-3024 five times (catcher parts) but the reproduction on .61 and the floor with Robert are not done. Class c (capture and fix). Recommended: 2.0.1. Owner otgw-heap and otgw-bench-tester. See OTGW-field-data/_comms/2.0.0_gate_decision_sheet_2026-12-28.md.

Waivers after Robert's answer, DM 1587189956592279563, 2026-12-28 ~20:25 (laptop clock), verbatim: "Yes, waive these issues and move to 2.0.1". Waived for 2.0.0: AC #1, #2, #3, #4, #5, #6. Risk that stays: very low free heap (below 2 KB seen) under a stalled /ws reader plus REST load; one 503 at sat/status was seen. Follow-up: 2.0.1 (this task in milestone 2.0.1).

Waiver AC1 (Robert, DM 1587189956592279563): "Yes, waive these issues and move to 2.0.1" for "Reproduction plan executed: 09's load recipe (a stalled /ws reader + a browser page + REST polling at the TX cap) on .61 with a heap capture (hd_min_free_heap, max block, per-event deltas) that reproduces a dip below 2 KB, or shows it does not reproduce"

Waiver AC2 (Robert, DM 1587189956592279563): "Yes, waive these issues and move to 2.0.1" for "The consumer that takes the heap at the dip is named from the capture (allocation site or subsystem), with evidence"

Waiver AC3 (Robert, DM 1587189956592279563): "Yes, waive these issues and move to 2.0.1" for "A fix or a bounded limit keeps hd_min_free_heap above an agreed floor under the same load (floor decided with Robert), red/green on the reproduction"

Waiver AC4 (Robert, DM 1587189956592279563): "Yes, waive these issues and move to 2.0.1" for "Host test calls the real catcher code (wrapper + ring, not a re-implementation): a wrapped handler that lowers the allocator watermark is attributed (path id, step size), a handler that does not is not, two overlapping handlers mark the step shared; the test fails on origin/dev before the catcher and passes on it"

Waiver AC5 (Robert, DM 1587189956592279563): "Yes, waive these issues and move to 2.0.1" for "The wrappers and the ring allocate nothing (static storage, no String, no heap call; ADR-053, ADR-180), shown by the host test or a grep gate, and the static DRAM delta is measured from the build output of the old and the new esp32-combo build and reported in bytes (budget from the 2026-11-28 plan: ring under 200 B)"

Waiver AC6 (Robert, DM 1587189956592279563): "Yes, waive these issues and move to 2.0.1" for "Bench on .76 by otgw-bench-tester (prerelease build with the catcher): after a new hd_min step, device/info hd_dipsrc_* names the handler or path for that step and the latest-8 ring plus the lowest entry are readable; evidence in OTGW-field-data"

2026-12-29 otgw-docs re-scope for 2.0.1: the ticked ACs above were waived FOR 2.0.0 and deferred to 2.0.1 (Robert, DM 1587189956592279563 / interactive 22:30: waived for 2.0.0 and moved to 2.0.1); the fix is required in 2.0.1 (Robert 2026-12-29: fix all tasks in this release). New explicit fix ACs added below; the old waived ACs stay ticked with the waiver text.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.

Floor agreed with Robert for AC7: 10,240 bytes of lowest free heap (Robert DM 1587806998974562386, option 1 of the coordinator's question 1587806874324176897, 2026-12-30; passed on by the coordinator, otgw-docs did not read the DM). AC7 stays open until the load recipe has been run against this floor.

Floor for AC7, Robert, DM 1587806998974562386, 2026-12-30 12:18 UTC: 'optie 1: 10.240 bytes'. The bench request applies it to hd_min_free_heap, the field that AC7 names. The original load of this task (stalled /ws reader, page and REST polling together) was not found on any build from beta.823 on; the nearest run is beta.999 with REST load only, 11160 B. Bench request: OTGW-field-data/_comms/bench-request-3024/REQUEST.md. AC7 and AC8 stay open. Note: AC7 names unit .61, but that OTGW32 is on .76 since 25 November (same correction proposed for TASK-2954 AC3).
<!-- SECTION:NOTES:END -->
