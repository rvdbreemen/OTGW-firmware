---
id: TASK-2954
title: >-
  WebSocket send path unbounded on no-PSRAM boards: Nagle off on /ws gives an
  MSS pbuf per small frame (hd_min 140-392 B on .61)
status: Done
assignee: []
created_date: '2026-11-20T14:03:00Z'
updated_date: '2026-12-30T12:34:00Z'
labels:
  - firmware
milestone: m-4
dependencies: []
priority: high
ordinal: 1089000
field_updated_at:
  content: '2026-12-29T19:43:35.721Z'
workflow_history:
  - at: '2026-12-28T19:28:38Z'
    checked: {ac: [1, 2, 3, 4]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On .61 (OTGW32, no PSRAM, beta.403 loopback, SAT on) hd_min_free_heap fell to 140 B at 12:52:24 and 392/344 B in the poll10 run, while a /ws client from 192.168.88.32 (the laptop) was connected. Free heap fell 28.7 KB in 83 ms without any MQTT send, MQTT then refused ~25 packets (maxblk 3-7.7 KB), and +38.8 KB came back at the 'WebSocket[1] disconnected' (OTGW-field-data/bench-otgw32/2026-11-20_task2019-takeover-heap/run4-beta403/t2019-run4-61/telnet.raw 12:52:20-25). The /ws socket runs with Nagle off (ESPAsyncWebServer WebServer.cpp:112, AsyncTCP.cpp:1579), and under LWIP_NETIF_TX_SINGLE_PBUF (lwipopts.h:755) every small frame that is sent at once holds a ~1.5 KB MSS pbuf until ACKed, up to 16 per pcb. ADR-188/240 exclude /ws clients from the send cap, so nothing bounds WS send data. Preferred fix (architect memo): Nagle on the /ws pcb at WS_EVT_CONNECT (client->client()->setNoDelay(false), precedent networkStuff.ino:1285); fallback count-based backpressure (WS_MAX_QUEUED_MESSAGES build flag or skip textAll() when !availableForWriteAll()). TCP_OVERSIZE change rejected.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host or bench reproduction (slow /ws reader, hd_min) red on today's code, green on the fix
- [x] #2 Log latency on /ws stays below 250 ms with the fix
- [x] #3 Bench on an OTGW32 without PSRAM, with a slow /ws reader: hd_min stays above 10 KB
- [x] #4 ADR via otgw-architect once the measurement is in
- [x] #5 Fix the /ws send path so free heap and largest block stay bounded on a board without PSRAM under a slow /ws reader: hd_min stays above 10 KB.
- [x] #6 Host or bench reproduction (slow /ws reader, hd_min) red on the old code and green on the fix; log latency on /ws stays below 250 ms.
- [x] #7 ADR via otgw-architect once the measurement is in.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Robert's answer to question 21 of 23 (ADR-267, Nagle on /ws), interactive 14:30 on 2026-12-11: 'A: meten op marvin'. Measure first, before any code: one bench session on marvin-otgw32 (OTGW32, no PSRAM) with a build that carries ADR-266 and ADR-295, a slow /ws reader, with and without Nagle, n=3 per arm; the measure is the minimum heap above 10 KB and the log latency under 250 ms. The measurement task is TASK-2999 (the A/B build pair). The bench slot comes after SAT, remote telemetry and the boot path, in Robert's order. As put to him: if the dip stays above 10 KB without the change, ADR-267 is Rejected and nothing changes; if it drops below, this task lands (one line of code) and ADR-267 is accepted.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Architect memo (otgw-architect, 2026-11-20), pasted verbatim from its scratchpad ws-dip-memo.md:

# Decision memo: hd_min dips on .61 (no PSRAM), MQTT + WebSocket (otgw-architect, 2026-11-20)

Status: memo, not an ADR. ADR only after 09's discriminator (with/without /ws, beta.401).

## 1. The mechanism (verified in source, one caveat)

- ESP's lwipopts.h:755 sets `LWIP_NETIF_TX_SINGLE_PBUF 1` (arduino-libs esp32s3 = IDF 5.5.1; framework-espidf 5.5.1 port has the same line).
- tcp_out.c:238-244 (framework-espidf 5.5.1): under SINGLE_PBUF, `tcp_pbuf_prealloc()` sets `alloc = max_length` (= mss_local, about 1436 B) for EVERY new segment, whatever TCP_OVERSIZE, TF_NODELAY or TCP_WRITE_FLAG_MORE say. The Nagle/MORE heuristic (245-263) is compiled out.
- tcp_out.c phase 1 (`#if TCP_OVERSIZE`, ~496ff): a write that finds room in the LAST UNSENT segment is copied into that pbuf: no new allocation. That is the only coalescing left. Once a segment is sent (unacked), its room is gone.
- TCP_SND_QUEUELEN is not set by lwipopts, so opt.h:1400 applies: (4*5744+1435)/1436 = 16 pbufs per pcb.
- Result with Nagle off: every small write that is sent at once costs one ~1.5 KB pbuf until ACKed; ceiling about 16 x 1.5 KB = 24-25 KB per pcb.
- Caveat: liblwip.a is a prebuilt binary; the code is read from the matching IDF 5.5.1 source, not byte-verified against the .a.

## 2. Nagle is off on both sockets today

- MQTT: EMC_TCP_NODELAY (ADR-266 premise).
- /ws: ESPAsyncWebServer 3.11.2 WebServer.cpp:112 `_server.setNoDelay(true)`; AsyncTCP 3.4.10 AsyncTCP.cpp:1579 copies it to every accepted client, the /ws upgrade included.
- Precedent for turning it back on per socket: networkStuff.ino:1285 `debugTelnet.setNoDelay(false)`.

## 3. Arithmetic check: one /ws pcb does not explain all of it

- Observed: -28.7 KB in 83 ms, +38.8 KB at disconnect. Ceiling for one pcb: ~24-25 KB.
- Rest must come from elsewhere: AsyncWebSocket `_messageQueue` (WS_MAX_QUEUED_MESSAGES 32, AsyncWebSocket.h:17; `_closeWhenFull` default false, so it discards, not closes), client objects, or a second pcb from the same client. Open; ask 09 to log the /ws pcb snd_queuelen and the client queue length at the dip.
- Worst case structurally: MAX_WEBSOCKET_CLIENTS 3 (webSocketStuff.ino:60) x ~24 KB = ~72 KB pbuf on a heap that starts at ~68 KB. ADR-188 subtracts the /ws clients from its send cap (ADR-188 lines 106, 121; kept by ADR-240), so no gate bounds WS send data today. That is the gap.

## 4. Remedies weighed

(b) CONFIG_LWIP_TCP_OVERSIZE_QUARTER_MSS / DISABLE via a custom sdkconfig: REJECT.
- QUARTER_MSS: no effect; SINGLE_PBUF ignores TCP_OVERSIZE for the allocation size.
- DISABLE: does not build. init.c:232-233: `#error "LWIP_NETIF_TX_SINGLE_PBUF needs TCP_OVERSIZE enabled"`. Had it built, it would remove phase 1, the coalescing ADR-266's Nagle variant relies on.
- The knobs that would change pbuf size (LWIP_NETIF_TX_SINGLE_PBUF 0, a smaller TCP_MSS) live in the prebuilt liblwip.a (SINGLE_PBUF is hard-coded in lwipopts.h, not sdkconfig): a lib rebuild/hybrid compile, untested WiFi driver interaction, and slower HTTP serving. Not for 2.0.0.
- So (b) is NOT a joint MQTT+WS fix and does not change ADR-266. ADR-266 gets one context line later: CONFIG_LWIP_TCP_OVERSIZE_MSS must stay.

Preferred, the joint fix: Nagle on the /ws pcb, the same lever as ADR-266 on MQTT.
- One app-side line at WS_EVT_CONNECT: `client->client()->setNoDelay(false)` (AsyncWebSocket.h:261 accessor). No library change.
- With Nagle, small frames fill the oversize room of the one unsent segment (phase 1), so pbufs carry full payload; the queue is bounded by snd_buf (5744 B, about 4 pbufs, ~6 KB) instead of 16 small pbufs (~24 KB).
- Cost: 40-200 ms extra latency with the reader's delayed ACK; harmless for a live log. REST/static stay NODELAY.
- Test: add the /ws variant to the TASK-2949.5 A/B rig (same probe, same events, plus a slow /ws reader).

(a) Stricter WS heap gate on no-PSRAM boards: NOT as a heap tier.
- A heap-tier gate re-introduces what ADR-167 removed: needs a superseding ADR.
- It also gates at the wrong moment: textAll() only enqueues; the pbufs are allocated later in _runQueue() on the async_tcp task.
- If a bound is still needed after Nagle: count-based backpressure, not heap tiers. Options: skip textAll() when !otLogWs.availableForWriteAll(), or a lower WS_MAX_QUEUED_MESSAGES as a build flag (#ifndef-guarded, compiled from libdeps source, no library edit). ADR-167 untouched.

(c) App-side coalescing of log lines: only if Nagle fails the A/B. TCP does it for free; app batching adds a buffer, a timer and an ordering rule.

ADR-165 (N*=2 parallelism): untouched; this concerns the long-lived /ws stream, not request concurrency.

## 5. Component 1: the ~60 KB boot/connect/discovery dip without any WS client (beta.401)

- Belongs to ADR-266 / TASK-2949.5 (boot discovery is already one of its three events), plus ADR-265 pacer for the outbox.
- 60 KB is more than one MQTT pcb can hold (~24-25 KB), so other contributors are open: espMqttClient outbox copies, web UI serving at boot, discovery buffers. Not solved here; the 2949.5 probe should record the split.

## 6. Recommendation

1. Wait for 09's discriminator. If /ws confirmed: a small task "Nagle on the /ws socket" bench-tested in the 2949.5 rig on .61 and .63; ADR (new, or folded into ADR-266 as "Nagle on the long-lived publish sockets") via adr-kit after the numbers.
2. Do not pursue (b).
3. Count-based WS backpressure only as a fallback, with the WS_MAX_QUEUED_MESSAGES flag the cheapest form.

2026-12-07 00:15 otgw-architect: Robert, interactive 2026-12-07 00:01 (option label picked in the question dialog, relayed verbatim by the coordinator at 00:03 from its log; no DM id), verbatim: 'A: accepteren na de .61-meting (Aanbevolen)'. Coordinator's reading: ADR-265 and ADR-266 are accepted after the .61 measurement shows hd_min > 10 KB and /ws log latency < 250 ms; the acceptance itself is still his explicit yes once the numbers are in. Nothing accepted yet.

AC3 has a new text. Robert, interactive in the coordinator session, read back 19:20 on 2026-12-24: "Ja, tekst aanpassen (Recommended)". Old text: Bench .61 discriminator with /ws: hd_min stays above 10 KB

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

2.0.0 gate 2026-12-28 (otgw-docs): To Do, 0 of 4 ACs. Code shipped in 2.0.0 line: none. Bench evidence in OTGW-field-data/bench-76/2999. Class c (reproduction and fix, WebSocket send path on no-PSRAM boards). Recommended: 2.0.1, or Robert waives the ACs. Owner otgw-heap. See OTGW-field-data/_comms/2.0.0_gate_decision_sheet_2026-12-28.md.

Waivers after Robert's answer, DM 1587189956592279563, 2026-12-28 ~20:25 (laptop clock), verbatim: "Yes, waive these issues and move to 2.0.1". Waived for 2.0.0: AC #1, #2, #3, #4. Risk that stays: a slow /ws reader on a board without PSRAM can take the free heap low (140 B seen) and MQTT refuses packets until it closes. Follow-up: 2.0.1 (this task in milestone 2.0.1).

Waiver AC1 (Robert, DM 1587189956592279563): "Yes, waive these issues and move to 2.0.1" for "Host or bench reproduction (slow /ws reader, hd_min) red on today's code, green on the fix"

Waiver AC2 (Robert, DM 1587189956592279563): "Yes, waive these issues and move to 2.0.1" for "Log latency on /ws stays below 250 ms with the fix"

Waiver AC3 (Robert, DM 1587189956592279563): "Yes, waive these issues and move to 2.0.1" for "Bench on an OTGW32 without PSRAM, with a slow /ws reader: hd_min stays above 10 KB"

Waiver AC4 (Robert, DM 1587189956592279563): "Yes, waive these issues and move to 2.0.1" for "ADR via otgw-architect once the measurement is in"

2026-12-29 otgw-docs re-scope for 2.0.1: the ticked ACs above were waived FOR 2.0.0 and deferred to 2.0.1 (Robert, DM 1587189956592279563 / interactive 22:30: waived for 2.0.0 and moved to 2.0.1); the fix is required in 2.0.1 (Robert 2026-12-29: fix all tasks in this release). New explicit fix ACs added below; the old waived ACs stay ticked with the waiver text.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.

2026-12-30, closing on the measurement, no code change. Robert chose option A (close on the measurement of 2026-12-24) over option B (first a heavier reproduction on 2.0.2-beta.4): "A", Discord DM 1587806423289700473, 2026-12-30, a reply to 1587805968597782640 (passed on by the coordinator; otgw-docs did not read the DM). Nagle on /ws, the fix this task proposed, was rejected by him on 2026-12-24 at 22:34: "5 ja" (ADR-267, status Rejected).

Evidence, read back in the raw data on 2026-12-30 by Claude-dev-2 (OTGW-field-data/bench-76/2999/a.jsonl and b_calc.out, ledger _builds/2.0.0-beta.855+3ede088.md lines 72 to 82). OTGW32 without PSRAM, 2.0.0-beta.855+3ede088, one slow /ws reader, 5 minutes per run, today's setting (Nagle off): hd_min_free_heap after the run 65252, 55564 and 55196 B, limit 10240 B; lowest largest free block 31732, 31732 and 40948 B; no restart, hd_ws_alloc_fail 0. With Nagle on: 60660, 57148 and 53584 B, so no difference shown (the averages are 1540 B apart, the runs without Nagle 10056 B).

Latency, Nagle off, 4 periods of 3 minutes: arrival on /ws minus arrival on telnet, p95 -23, -34, -30 and -37 ms, limit 250 ms. A comparison between two channels with a normal reader, not the full delay and not with the slow reader.

Waiver AC5 (Robert, DM 1587806423289700473, 2026-12-30): "A" for "Fix the /ws send path so free heap and largest block stay bounded on a board without PSRAM under a slow /ws reader: hd_min stays above 10 KB." Nothing was changed in the send path. The condition itself was measured and holds without a fix: at least 55196 B.

Waiver AC6 (Robert, DM 1587806423289700473, 2026-12-30): "A" for "Host or bench reproduction (slow /ws reader, hd_min) red on the old code and green on the fix; log latency on /ws stays below 250 ms." There is no red: the old code already stays above the limit with this reader, and there is no fix to turn green.

AC7 is met by ADR-267: the measurement is in it, status Rejected, 2026-12-24.

Follow-up for the residual risk named in the AC5 and AC6 waivers: TASK-3952 (measure a slow-but-not-stalled /ws reader under the TASK-3024 load recipe, milestone 2.1.0).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed on a measurement, without a code change. On an OTGW32 without PSRAM with one slow /ws reader the lowest free heap stayed at 55196 B or more in 3 of 3 runs, limit 10240 B (2.0.0-beta.855+3ede088, OTGW-field-data/bench-76/2999). AC7: ADR-267, Rejected by Robert on 2026-12-24 ("5 ja"). AC5 and AC6 waived by Robert, "A", DM 1587806423289700473, 2026-12-30, in answer to the choice between closing on this measurement and a heavier reproduction first; the full text of both ACs is in the notes. AC1 to AC4 were ticked on 2026-12-28 as waivers for 2.0.0, not as evidence. Risk that stays: another kind of slow reader was not measured (ws_txpbuf_max was 16 with and without Nagle), SAT was off, no page was open, and beta.855 is older than the network library changes of TASK-3235 and TASK-3812. Follow-up: TASK-3024, which covers a stalled reader together with an open page and REST polling; a reader that keeps reading slowly is covered by no task.
<!-- SECTION:FINAL_SUMMARY:END -->
