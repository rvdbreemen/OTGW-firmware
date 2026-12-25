---
id: TASK-2999
title: >-
  WebSocket /ws A/B with Nagle on the ws socket (after the TASK-2949.5 MQTT
  soak; HTTP and 25238 stay NoDelay)
status: Done
assignee: []
created_date: '2026-11-21T08:18:00Z'
updated_date: '2026-12-24T21:51:42Z'
field_updated_at:
  content: '2026-12-24T21:51:42.106Z'
  status: '2026-12-24T21:51:42.106Z'
labels:
  - mqtt
  - websocket
  - heap
milestone: 2.0.0
dependencies:
  - TASK-2949.5
priority: medium
ordinal: 1124000
workflow_history:
  - at: '2026-12-24T20:13:16Z'
    checked: {ac: [2]}
  - at: '2026-12-24T21:36:59Z'
    checked: {ac: [1, 3, 4]}
  - at: '2026-12-24T21:51:42Z'
    from: To Do
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's decision 2026-11-21 (relayed by the coordinator): 'Volg het advies. MQTT afmaken. Na soak de websocket testen met Nagle en webserver zo laten.' Order: (1) finish MQTT Nagle in TASK-2949.5 (.63, per-event incl. republish, 60 min soak, then the ADR-266 Accept to Robert). (2) AFTER that soak, this task: an A/B of Nagle on the /ws socket only: client()->setNoDelay(false) at the ws connect (webBeginRequest/onEvent), no library change. (3) HTTP port 80 and port 25238 stay NoDelay; telnet 23 already has Nagle. Basis: the architect's ADR-267 draft. Method as TASK-2949.5 on the NAS: n=3 boots per arm alternating, arm identified by sha256, bench by otgw-bench-tester.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 One image carries both arms: wsnagle 0 and wsnagle 1. Before each run the value is read back from /api/v2/debug and stands in the build ledger with the githash and the sha256.
- [x] #2 On an OTGW32 without PSRAM, 3 restarts per arm, the arms in turn, with one slow /ws reader and no other page load: lowest free heap (hd_min_free_heap), largest free block and ws_txpbuf_max per run. wsnagle is not kept over a restart, so it is set again before the /ws client connects.
- [x] #3 Live-update latency per arm: /ws frame timestamp vs the same value on MQTT/telnet, p50/p95, with build githashes and config per run
- [x] #4 Decision to Robert by DM (via the coordinator) with the numbers; if Nagle on /ws is chosen, ADR-267 updated and the setting placed in one spot with a comment citing the ADR and numbers
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-docs, on the coordinator's order (no new task: this is the Nagle A/B task). Robert answered question 21 of 23 (ADR-267, Nagle on the WebSocket /ws) interactive 14:30 (the time the answer batch of questions 18 to 23 (the batch came back between 14:26 and 14:30; stamped with the end of that window) reached the coordinator; the harness gives no per-answer minute), by picking the option labelled 'A: meten op marvin' (label as relayed by the coordinator): measure first on marvin-otgw32 (OTGW32, no PSRAM), build with ADR-266 and ADR-295, a slow /ws reader, with and without Nagle, n=3 per arm; success lines: minimum heap above 10 KB and log latency under 250 ms. The bench slot comes after SAT, remote telemetry and the boot path, in his order. The plan is also in TASK-2954. As put to him: if the dip stays above 10 KB without the change, ADR-267 is Rejected; if it drops below, TASK-2954 lands (one line of code) and ADR-267 is accepted. AC4 (decision to Robert by DM with the numbers) stays as it is. Nothing ticked.

Landed on dev with aed94ad3e (2.0.0-beta.736), pushed 2026-12-22 16:05:21, alpha message 1584950023442010163. Build: ino.bin sha256 7bc47a827171. evaluate.py --quick on aed94ad3e: 110 passed, 0 warnings, 0 failed. Short bench check of that binary PASS on .63 (Classic S3, PSRAM) and .76 (OTGW32, no PSRAM): over the web app and filesystem, MQTT connected, page 200, no crash log, settings diff empty.

What landed is a prerelease switch at run time (wsnagle, default 0, for /ws connections opened after the change) and ws_txpbuf_max, not a pair of builds. tests/test_ws_nagle_knob_2999.py: 3 tests OK on 82272efca. Both bench units report wsnagle 0. So both arms can run in one image, and AC1 as written (two builds, objdump, different sha256) no longer fits; its text needs a new version before the run. No AC is ticked. The A/B run has not been done, and its bench slot is planned after SAT, remote telemetry and the boot path.

2026-12-24 otgw-docs: AC1 and AC2 have a new text: the switch is in the image, and the counter web_sndq_hwm does not exist in the firmware. Robert, interactive in the coordinator session, read back 14:24 on 2026-12-24: "Ja, beide (Recommended)" (for this task and TASK-3515). The go line of 2026-12-11 stays: lowest free heap above 10 KB and log latency under 250 ms. The same run serves TASK-2954 AC1 to AC3. The run comes after the RC3 measurements.

Old text of AC1: A/B build pair: arm ws-nagle (setNoDelay(false) on the /ws client at connect) vs control, one source difference, proven by objdump and different sha256

Old text of AC2: n=3 boots per arm on a bench unit (otgw-bench-tester, NAS method): hd_min_free_heap, largest free block, web_sndq_hwm, largest drop inside one loop() with a /ws client connected

Correction, 2026-12-24 otgw-docs: the run gives the numbers for TASK-2954, but it does not close AC3 of that task. AC3 names another unit (.61) and this run is on .76. A new text for AC3 is with Robert.

Bench 2026-12-24, otgw-bench-tester. **Outcome by the go line of 2026-12-11: row 1. Without Nagle the free heap stays above 10 KB in all 3 valid runs, so ADR-267 is proposed for Rejected.**

Unit .76 (OTGW32, no PSRAM), 2.0.0-beta.855+3ede088, bench-request-2999-2954-nagle-ws.md. This is the state of 855; TASK-3235 and TASK-3812 still change the network library.

| Part A, 5 min per run, slow reader | run 1 (off) | run 2 (on) | run 3 (on) | run 4 (off) | run 5 (off) | run 6 (on) |
|---|---|---|---|---|---|---|
| hd_min_free_heap before, B | 71020 | 80676 | 70892 | 79068 | 75220 | 70560 |
| hd_min_free_heap after, B | 65252 | 60660 | 57148 | 55564 | 55196 | 53584 |
| largest free block, lowest 1 s sample, B | 31732 | 38900 | 32756 | 31732 | 40948 | 32756 |
| ws_txpbuf_max | 16 | 16 | 16 | 16 | 16 | 16 |
| lines received | 135 | 205 | 136 | 174 | 174 | 171 |

- No difference between the settings shown: means 58671 B (off) and 57131 B (on), 1540 B apart; the runs without Nagle alone are 10056 B apart.
- Lines received 483 (off) and 512 (on), 6 %, under the 10 % of the request.
- Part B, latency: p95 of /ws minus telnet between -37 and 0 ms in all 8 passes, limit 250 ms. /ws came about 55 ms BEFORE telnet, so this is only a comparison between two channels, not the full delay.
- No restart, no crash log, hd_ws_alloc_fail 0. Settings and settings.ini equal afterwards.

Choices: reader with a receive buffer of 256 B that takes 128 B every 2 s (ws_txpbuf_max 16 against 1 to 2 for a normal reader in the pilots); replay of the built-in lines at 4 per second; SAT off during the runs; telnet open.

Limits:
- ws_txpbuf_max was 16 with and without Nagle. So this reader shows that the heap holds, not that Nagle never helps.
- Laptop CPU was at or near 100 % in part A and 65 to 100 % (medians) in part B.
- web_sndq_hwm and the largest drop inside one loop() were not measured (they are no longer in AC2).
- Not covered: more readers, a page open at the same time, a real boiler, the Classic.

Evidence: OTGW-field-data/bench-76/2999/ (a.jsonl, b_calc.out, pilot.out, pilot2.out, restore.out). The *.local files hold private values.

AC2 ticked by otgw-docs after reading a.py and a.jsonl: six restarts (boot 397 to 402), order 0 1 1 0 0 1, wsnagle written and read back after each restart and before the /ws client connects, one slow reader, and the three values per run. Not ticked: AC1, AC3 (its text asks for the time stamp of the frame against MQTT or telnet, and p50 and p95 per run are in b_calc.out), AC4 (decision of Robert).

AC4: decided. Robert, typed in the coordinator session, 22:34 on 2026-12-24: "5 ja 6 ja 7 ja". Point 5 was: reject ADR-267 (Nagle on the web page socket) and close AC4 of this task, asked with the numbers of beta.855 on .76. It was asked in the chat, not by DM. Nagle is not chosen, so the second half of AC4 does not apply. Limits: the slow reader of this run never showed a case where Nagle helps, and TASK-3235 has changed the network library since.

AC1 and AC3 ticked by otgw-docs from the build ledger of beta.855 and the scripts. AC1: one image, wsnagle written and read back over /api/v2/debug/restgate before each run; each ledger line holds the value, the githash and the sha256. AC3: part B, 4 runs of 2 passes: the moment a log line arrives on /ws against the same line on telnet, p50 and p95 per pass, with githash and wsnagle per ledger line. It is the arrival at the reader, a comparison between two channels and not the full delay. The task is not Done yet: the new status of ADR-267 has to be on dev first.

Ledger lines behind the ticks, file OTGW-field-data/_builds/2.0.0-beta.855+3ede088.md. AC1: lines 72 to 81, ten runs of one image, each with the value of wsnagle, the githash and the sha256; a.py and b.py read the value back over /api/v2/debug/restgate, and b.py stops when it differs. AC3: lines 78 to 81, p50, p95 and max per pass for each setting. otgw-docs ticked AC1 and AC3 first and checked these lines and scripts afterwards, 22:37 on 2026-12-24.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Nagle stays off on the live log connection of the web page (/ws). The A/B on beta.855 showed no benefit, and Robert rejected ADR-267 (on dev in 6c05c9d6d). MQTT keeps Nagle (ADR-266). No firmware change came from this task.

Robert, typed in the coordinator session on 2026-12-24: 22:34 "5 ja 6 ja 7 ja", point 5 = reject ADR-267 and close AC4; 22:44 "Gebruik geen Nagle", about the web page connection.

Evidence, by line of the build ledger OTGW-field-data/_builds/2.0.0-beta.855+3ede088.md, bench unit .76 (OTGW32 without PSRAM):
- AC1: lines 72 to 81. Ten runs of one image (githash 3ede088, one sha256), each line with the value of wsnagle, read back from the gateway before the run.
- AC2: lines 72 to 77, summary in line 82. Three restarts per setting, one slow reader. Lowest free heap 65252, 55564 and 55196 B without Nagle, 60660, 57148 and 53584 B with Nagle, limit 10240 B. The averages are 1540 B apart, the runs within one setting up to 10056 B: no difference shown.
- AC3: lines 78 to 81. Arrival on /ws minus telnet, p95 per pass: -23, -34, -30, -37 ms without Nagle, -31, -28, -33, 0 ms with Nagle, limit 250 ms.
- AC4: the words of Robert above. Asked with the numbers in the chat, not by DM. Nagle is not chosen, so the second half does not apply.

Not shown:
- The speed was measured with a normal reader, not with the slow one, and against telnet, not against the moment the gateway made the line. It is a comparison of two channels, not the full delay.
- With the slow reader the longest send queue was 16 buffers with and without Nagle. So this reader never showed a case where Nagle helps; another kind of slow reader could.
- Four replayed lines per second, SAT off, no page open, no real boiler, not on the Classic. The laptop CPU was at or near 100 % in the memory runs.
- It is the state of beta.855. TASK-3235 (beta.861) changed the network library afterwards.

The test switch wsnagle is still in the firmware, default 0 (off).
<!-- SECTION:FINAL_SUMMARY:END -->
