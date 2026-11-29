---
id: TASK-3025
title: >-
  ADR-107 heap recovery: drop /ws clients by aborting their TCP instead of a WS
  close (likely AC3 entry into the stuck DISCONNECTING state)
status: Done
assignee:
  - '@otgw-dev'
created_date: '2026-11-22T01:58:00Z'
updated_date: '2026-11-29T07:16:00Z'
labels:
  - heap
  - websocket
  - adr
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1139000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Parent: TASK-3024. ADR-107's action 1 (emergencyHeapRecovery, helperStuff.ino:1313-1317) calls doWebSocketDisconnectAll() = otLogWs.closeAll(): a WS-level close that sets WS_DISCONNECTING and queues a close frame. At CRITICAL heap that frame may not leave, the TCP stays open, the client receives nothing (TASK-3017 AC3, 174 min; consistent with the data, not proven: heap 3132 B at 22:00:32, a recovery line lost). It also frees no memory until the close completes, which is the point of the action. Proposal: abort the /ws TCP (RST, the queue freed at once). Design constraints: emergencyHeapRecovery runs on the loop task and the library's client list/lock are private, so the abort needs a safe cross-task path (e.g. a flag the async_tcp side acts on, or the locked client(id) plus AsyncClient::abort(), with the deletion race analysed). ADR check: ADR-107's Decision names 'webSocket.disconnect() (close-all variant)', so switching to an abort changes the decided mechanism: a superseding ADR via adr-kit (Proposed, to Robert), not an edit.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Design note: which task does the abort, why it is safe against the async_tcp deletion of the client, and the superseding ADR (Proposed) that replaces ADR-107 action 1
- [x] #2 Host test: at CRITICAL the recovery aborts every /ws connection (RST) instead of a WS close; red on the code before
- [x] #3 Bench: a forced CRITICAL (or a reproduction) shows the /ws client gone at once with its memory back, and a web UI tab reconnecting
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-22 reproduction (otgw-bench-tester, 2 h AC3 capture on 045e1fd, .61; relayed by the coordinator): at 05:17:42 a '[heap-recovery]' (ADR-107, closeAll()) was followed by 73 s of /ws silence until the 70 s rx timeout of TASK-3017 freed the client; the same pattern at 04:08:04. So ADR-107's WS-level close leaves the client stuck outside WS_CONNECTED until the rx timeout; an abort would end it at once.

2026-11-22 ADR-295 Proposed (number 295: 294 is held by the unpushed TASK-3021 lane). Decision: at CRITICAL heap, ADR-107 action 1 aborts each tracked /ws pcb in lwIP (local port 80 + remote IP/port recorded on WS_EVT_CONNECT) under LOCK_TCPIP_CORE() walking tcp_active_pcbs (pattern of platformTcpActivePcbCount, platform_esp32.h:497-503), instead of otLogWs.closeAll(). Safe against the async_tcp deletion: no AsyncClient/AsyncWebSocketClient pointer is used; a pcb is only touched while lwIP's own list holds it; tcp_abort() runs AsyncTCP's tcp_error in that context, which clears client->_pcb at once and posts the error event, so the library erases the client on async_tcp as for a peer RST. ADR-107 actions 2/3, rate limit and debug line stand. adr_lint: only ADVISORY OPEN_QUESTIONS_UNRESOLVED (the acceptance question to Robert). Code waits for Robert's answer.

2026-11-26 otgw-dev: heaprec re-cut onto origin/dev as its own branch (lane/heaprec): commit 1 = bench hook only (telnet key K, prerelease only, closeAll() control image), commit 2 = the abort (platformTcpAbortWhere, wsAbortMatch, hd_ws_recovery_abort), commit 3 = host test of the real abort walk + byte-order source pins. The plain hold H (floor 4096 B) can never reach CRITICAL (free < 3072 B), so K (target 2560 B, floor 1792 B, self-release 2 min) is the only way the recovery runs on a unit. Bench plan: OTGW-field-data/_comms/t3_bench_recipe.md (control image first).

2026-11-26 otgw-dev: lane/heaprec commit 2 = the abort of the tracked /ws pcbs under the lwIP core lock (platformTcpAbortWhere in platform_esp32.h, wsAbortMatch on port 80 and the tracked remote ip/port, collect at most 8 then abort), trigger HEAP_CRITICAL via emergencyHeapRecovery (at most once per 30 s), counter hd_ws_recovery_abort in /api/v2/device/info, tests/test_ws_rx_timeout_reap.py. ADR-295 stays Proposed until the architect accepts it after the .61 K bench.

2026-11-26 otgw-dev: lane/heaprec commit 3 = tests/test_platform_tcp_abort_where.py: the real platformTcpAbortWhere() cut from the header against a fake lwIP pcb list (select, all_adjacent, cap8, nullmatch, empty), the real wsAbortMatch(), static wiring pins, and the byte-order source pins (AsyncTCP remoteIP/getRemotePort and the Arduino IPAddress keep the raw lwIP word; skipped when the sources are not on the machine, OTGW_ASYNCTCP_SRC / OTGW_ARDUINO_CORE). The use-after-free corner (AsyncTCP error callback while the loop task holds the lwIP lock) cannot be stubbed on the host: the .61 K bench is its only test.

Review by otgw-poc-dev (read-only) 2026-11-26, F = code read, I = inference: the abort path is sound (AsyncTCP 3.4.10 tcp_error sets _pcb = nullptr under the core lock, AsyncTCP.cpp:496-512, no double abort). Taken over: the [heap-recovery] line now carries ws_tracked_before / ws_aborted / ws_tracked_after (a failed new(nothrow) of the error event would leave a tracked row), and the glued comment at hd_ws_recovery_abort is fixed. For the bench request: the deep hold floor of 1792 B free is below what WiFi/lwIP/async_tcp tolerate, so the unit may panic or lose WiFi inside the 2 min, and a loop stall means no self-release; plan K with 1 to 3 /ws clients incl. one DISCONNECTING, check iWsRecoveryAborts == clients, tracked rows 0 afterwards, free heap before/after, no async_tcp panic. Facts: the trigger is getHeapHealth() == CRITICAL, TOTAL free heap < 3072 sampled each loop with a 30 s rate limit (OTGW-firmware.ino:1110, helperStuff.ino:1138), NOT the largest block (do not quote max-block numbers as its margin); TASK-1386 saw min free 2240 with entered_critical 0 once (sampling misses dips): ask for fleet entered_critical/min-free values before claiming it never fires normally. v2.js reconnects after a fixed 5000 ms without jitter (v2.js:3039): optional web UI follow-up, not in this release.

2026-11-27 otgw-dev: architect review of 22ed5c09f (review_heaprec_22ed5c09f_adr295.md) F1-F3 answered with comments only, no logic change: ws_tracked_after in the [heap-recovery] line is read in the same pass as the abort and is not leak evidence; leak check = device/info ws_clients[] about 5 s later. IPv6 /ws client not aborted (missed, never wrong match); wsTrack rows read without a lock (torn row harmless). Tests: test_platform_tcp_abort_where 13 OK (1 skipped), test_ws_rx_timeout_reap 9 OK, test_heaphold_hook 12 OK.

otgw-architect verification 2026-11-27 21:xx (D-class triage): AC1 holds: the design is ADR-295 (Accepted, partly supersedes ADR-107 action 1), Decision section: abort under LOCK_TCPIP_CORE() on tcp_active_pcbs only, no AsyncClient pointer touched; review note OTGW-field-data/_comms/review_heaprec_22ed5c09f_adr295.md. AC2 holds: tests/test_platform_tcp_abort_where.py (real platformTcpAbortWhere() against a fake pcb list) green in a run of 16 passed 1 skipped (21:xx); commit 9098f99ec states red on the header before the helper and on 5 mutants. OPEN: AC3 is a bench AC for otgw-bench-tester: evidence OTGW-field-data/_train/20261127-heaprec-K.md:13 (ws_aborted=2, both RST, tabs back after 5.1 s) and :40 (free heap back, no reboot).

2026-11-27 otgw-bench-tester, AC3 evidence (read by me in this session; OTGW-field-data/_train/20261127-heaprec-K.md section FIX 454+7d73b37, lines 10-13 and 40, run data bench-63/2026-11-27_K, NAS K63fix/K63comb): .63 (PSRAM), heap driven below 3072 B by the telnet K hold (forced CRITICAL), 3 runs all PASS. Run 1: [heap-recovery] before=3044 after=6520 ws_tracked_before=2 ws_aborted=2 ws_tracked_after=0 (09:29:19.558); hd_ws_recovery_abort 2 -> 4; both /ws clients got an RST 14 ms later, tab reconnect after 5.1 s, freeheap 34984 -> 31496; no panic, bootcount 433 unchanged, crashlog unchanged. Counter delta equals the sum of ws_aborted (2) per run; 10 min after the hold the free heap is back (~31.3 KB with 2 tabs, same as before), no reboot.

Caveat for AC3: the tabs are emulated raw /ws clients with a fixed 5 s reconnect (kbench/armtest tools), not a real browser tab; the browser reconnect logic itself (backoff, paused state) was checked separately on 7d20639 with a fake WebSocket in the real v2.js (TASK-3124, bench-61/2026-11-27_B2/ui). Also: HTTP is unreadable during the hold, so ws_clients[] is read after the release; 3 clean runs are evidence, not proof (ADR-301 arms n>=20 follow in the lane A matrix, still running).

2026-11-29 otgw-docs, AC1 NOTE (text left unchanged on purpose): AC1 still says 'the superseding ADR (Proposed)'. That was true when written (ADR-295 Proposed 2026-11-22); ADR-295 was Accepted on 2026-11-27 (status line read in this session: 'Accepted, 2026-11-27'), partly superseding ADR-107 action 1. The only edit to the AC block today was the removal of the three duplicate AC lines (the first block, with AC1 and AC2 ticked and AC3 open, was kept; AC3 ticked afterwards).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC block repaired 2026-11-29 (it held every AC twice with contradicting ticks; the duplicate lines were removed). AC1: ADR-295 (Accepted 2026-11-27, partly supersedes ADR-107 action 1) holds the design: abort of the tracked /ws pcbs under LOCK_TCPIP_CORE() on tcp_active_pcbs, no AsyncClient pointer touched; the AC text says Proposed, the ADR has since been accepted. AC2: fresh run 2026-11-29 on a tree at origin/dev: python -m pytest tests/test_platform_tcp_abort_where.py -q gives 12 passed 1 skipped (the skip is the byte-order source pin, which needs the AsyncTCP sources on the machine); tests/test_ws_rx_timeout_reap.py gives 9 passed; red on the old header recorded in commit 9098f99ec. AC3: bench evidence by the bench-tester, OTGW-field-data/_train/20261127-heaprec-K.md lines 10-13 and 40: unit .63, forced CRITICAL by the telnet K hold, 3 runs PASS, both /ws clients aborted (ws_aborted=2), RST 14 ms later, tab back after 5.1 s, free heap back, no reboot, counter hd_ws_recovery_abort equals the sum of ws_aborted. Not verified: the tabs were emulated raw /ws clients, not a real browser; 3 runs are evidence, not proof (the n>=20 arms of ADR-301 still run); the use-after-free corner against the AsyncTCP error callback has no host test.
<!-- SECTION:FINAL_SUMMARY:END -->
