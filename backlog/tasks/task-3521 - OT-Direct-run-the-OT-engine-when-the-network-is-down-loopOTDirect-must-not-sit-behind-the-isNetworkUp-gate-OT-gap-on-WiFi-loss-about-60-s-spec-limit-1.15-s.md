---
id: TASK-3521
title: >-
  OT-Direct: run the OT engine when the network is down, loopOTDirect() must not
  sit behind the isNetworkUp() gate (OT gap on WiFi loss about 60 s, spec limit
  1.15 s)
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-17T23:01:20Z'
updated_date: '2026-12-25T23:02:35Z'
field_updated_at:
  content: '2026-12-25T23:02:35.291Z'
labels:
  - bug
  - opentherm
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1443000
workflow_history:
  - at: '2026-12-24T11:53:44Z'
    checked: {ac: [3]}
  - at: '2026-12-24T12:01:56Z'
    unchecked: {ac: [3]}
  - at: '2026-12-24T12:42:51Z'
    checked: {ac: [3]}
  - at: '2026-12-25T23:02:35Z'
    checked: {ac: [2, 5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On OT-Direct the ESP is the gateway, yet doBackgroundTasks() calls loopOTDirect() only inside if (isNetworkUp()) (OTGW-firmware.ino:1130, :1150, else-comment :1175 at origin/dev 51436b73e). After a WiFi loss loopWifi() makes two 30 s attempts before the AP fallback makes isNetworkUp() true again, so the unit sends no OpenTherm frame for about 60 s (reported by the PIC firmware author on an OTGW32, 2026-12-17); with the setting wifinoportal on it stays silent until WiFi returns. The OpenTherm spec asks the master for a frame at least every 1 s plus 15 % (v4.2 p.26-27) and calls Vlow without a valid frame for 5 s or more a software short-circuit, a heat demand (p.24). Source: improvement 1 of the OT timing analysis (OTGW-field-data/_comms/ot_timing_analysis_2026-12-17.md, local file, code read at origin/dev 8b976ac65). Change: call loopOTDirect() (and what it needs) outside the isNetworkUp() block, still guarded by isOTDirectEnabled() and the flash guards. No ADR needed (bug fix inside the existing architecture, ADR-047).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 RED on the old build: OTGW32 with a boiler simulator, access point and uplink switched off for 120 s, the longest gap between master frames is measured and recorded in the build ledger; expected about 60 s (any value above 5 s confirms the defect); the method (frame counter or an external monitor on the boiler line) is named in the note
- [x] #2 GREEN on the fix: the same 120 s run shows a longest gap between master frames of 1150 ms or less; falsified, and the task stays open, if any gap above 1150 ms appears in the run
- [x] #3 Same run with the setting wifinoportal on: the longest gap is 1150 ms or less (the old build stays silent until WiFi returns)
- [x] #4 Every call reachable from loopOTDirect() that needs the network (WebSocket JSON, MQTT publish, frame queue to consumers, REST state refresh) is listed with file:line and the result 'drops or queues without a network'; no new crash or heap growth path
- [x] #5 10 minutes with the network off: free heap and largest block show no downward trend and the loop gap watermark stays under 1000 ms (numbers in the build ledger)
- [x] #6 Unchanged behaviour: the engine still does not run while ESP or PIC flashing is active, handleOTDirectBridgeStream() stays inside the network gate, the PIC path (combo build with a PIC) is not touched
- [x] #7 A host guard test fails when loopOTDirect() is only reachable from inside an isNetworkUp() block of doBackgroundTasks() (a source guard, not proof of behaviour: the proof is the bench run above)
- [ ] #8 Field row: after the beta that carries it, one WiFi-loss event on an OT-Direct unit shows no master frame gap above 1150 ms; or Robert records a waiver in his own words
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. doBackgroundTasks(): move loopOTDirect() + connProbe(CPROBE_POST_OTD) out of the isNetworkUp() block into its own block guarded by HAS_DIRECT_OT, !isFlashing() and isOTDirectEnabled(); position unchanged relative to handlePICSerial() when the network is up (helper runOTDirectEngine() called at the same spot and in the network-down branch). handleOTDirectBridgeStream() stays inside the gate. PIC path untouched.
2. AC4 inventory of network sinks reachable from loopOTDirect() with file:line.
3. Host source guard test (tests/) that fails when loopOTDirect() is only reachable inside the isNetworkUp() block.
4. Prerelease bump, build esp32-combo, evaluate --quick, run_tests.
5. Bench ACs 1,2,3,5 and field AC8 via the bench-tester (not possible from this cloud session).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Related: TASK-3522 (frame gap counter and histogram) makes the gap measurement of AC1 and AC2 possible without a second OTGW; until it exists the gap is measured with an external monitor on the boiler line or the USB serial frame log. Source analysis: improvement 1 of OTGW-field-data/_comms/ot_timing_analysis_2026-12-17.md (local), code read at origin/dev 51436b73e: gate at OTGW-firmware.ino:1130, handleOTDirectBridgeStream :1149, loopOTDirect :1150, else-comment :1175. Not verified: the physical line level during the stall and the relay semantics (schematic not read).

2026-12-20 (cloud session, commit 2269806): AC4 inventory, network sinks reachable from loopOTDirect() with the network down. All drop or are bounded, none waits on the network:
- OT frames: bridgeFrameToParser()/emitSummaryLine()/synthesizeResponse() -> enqueueOTFrame() / processOT() (OTGW-Core.ino:487-500): fixed-depth FreeRTOS queue (OTGW-Core.ino:466, OT_FRAME_QUEUE_DEPTH), full -> otFrameQueueDrops++, drained in loop() by drainOTFrameQueue() (OTGW-firmware.ino, loop(), outside the network gate already).
- MQTT: sendMQTTData() returns false when !settings.mqtt.bEnable, !mqttPublishAllowed or !MQTTclient.connected() (MQTTstuff.ino:2171-2174) -> drops; loopFlameRatio() publishes only if state.mqtt.bConnected (OTDirect.ino:2873-2879) -> drops.
- WebSocket: sendLogToWebSocket() (webSocketStuff.ino:546-561) needs hasWebSocketClients() (otLogWs.count()>0, :264-266) and canSendWebSocket() (helperStuff.ino:1321); a client whose TCP died with the WiFi stays counted until AsyncTCP drops it, its queue is bounded by AsyncWebSocket -> queues bounded, then drops. Called from otDirectBridgeEvent() (OTDirect.ino:1066-1083).
- TCP 25238: otDirectBridgeWriteLine() (OTDirect.ino:1089-1095) -> AsyncSimpleTelnet::write() copies into a fixed TX ring (src/libraries/SimpleTelnet/src/AsyncSimpleTelnet.h:478-541, space() check) -> drops when full or no client. handleOTDirectBridgeStream() (reads 25238) stays inside the gate.
- REST state refresh: updateOTDirectStatus() (OTDirect.ino:1633) writes state.otd only, no I/O.
- Debug/telnet: OTDDebug*/Debug* already run from loop() regardless of the network (SimpleTelnet, bounded).
Not covered by reading: heap trend with a stale WebSocket client during a long outage -> AC5 bench run.

2026-12-20: the AC4 sinks are now also gated on the link by TASK-3617 (Robert: no MQTT outbox or WebSocket queue filling while the network is down). Host test renamed to tests/test_otd_engine_network_down.py (family otd; test_gate.py flagged the old name as belonging to no area) and stubs netLinkEdgeTick().

Part of epic TASK-3622 (bench handover, 2026-12-20): its plan gives the bench order and the builds to use for this task.

2026-12-22 otgw-docs: AC4 ticked on the inventory of 2026-12-20 in these notes; its line numbers are old, the sinks were not traced again, and the heap trend with a stale WebSocket client stays with AC5. AC6 ticked on the code read on origin/dev c0e1f5017: the engine runs only outside the ESP and PIC flash branches, or behind !isFlashing() when the network is down, and handleOTDirectBridgeStream() is inside isNetworkUp(). AC7 ticked: tests/test_otd_engine_network_down.py ran 6 OK on 2026-12-22; its red on the old code is in commit 2269806c4. To In Review. Open: AC1, AC2, AC3, AC5 (bench runs on an OTGW32 with the network off; the /ottiming gap counter stays 0 on the RMT transmit path, so another gap measurement is needed) and AC8 (field WiFi-loss event or a waiver by Robert).

2026-12-24: the measurement on the old build (AC1) lapses; the measurement on the new build stays. Robert, interactive in the otgw-docs session, answer read 02:18 on 2026-12-24: "Ja, laten vervallen (Recommended)". Known when he answered: the host test shows the old fault.

Waiver AC1 (Robert, interactive 02:18): "Ja, laten vervallen (Recommended)" for "RED on the old build: OTGW32 with a boiler simulator, access point and uplink switched off for 120 s, the longest gap between master frames is measured and recorded in the build ledger; expected about 60 s (any value above 5 s confirms the defect); the method (frame counter or an external monitor on the boiler line) is named in the note"

2026-12-24 10:34: a router block of the unit counts as "access point switched off" for AC2 and AC3. Robert, interactive in the coordinator session between 10:33 and 10:34: "Ja, blokkade telt (Recommended)". Difference: with a block the unit still sees the network name and is refused; our code only looks whether there is a connection. Risk that stays: the Espressif WiFi part may react differently when the access point is really off; not investigated. Follow-up task: none. Robert allowed the block on this day only, for .76 only ("Ja, vandaag, alleen .76 (Recommended)", 10:26), at most 15 minutes per block and one hour in total. The runs are not done yet, nothing is ticked.

2026-12-24 otgw-bench-tester, .76 (OTGW32), 2.0.0-beta.823+5d0cbb4, the router refused the unit; the unit counts its own frames and gaps, also without WiFi. Before the blocks, 3 minutes with WiFi: longest gap 1.138 s. AC3 met: wifinoportal on, 205 s without WiFi, longest gap 1.139 s, 0 gaps above 1.150 s, no restart. AC2 FAILED: default setting, page open, 695 s without WiFi, one gap of 1.193 s (limit 1.150 s); the counter keeps no time, so during the outage or at the return is not known. A later outage of 261 s without a page gave 0 new gaps; it does not cancel the failure. The run for AC2 is repeated on beta.835. AC5 not met: loop gap 407 ms, lowest free heap 19232 B (38476 before), smallest largest block 12276 B, free after the return 56904 B (59520 before); a trend during the outage cannot be read without a network. Risk that stays: an access point that is really off was not tested. Ledger 2.0.0-beta.823+5d0cbb4, 11:56 to 12:15.

AC2 on 2.0.0-beta.835+eab8669, OTGW32 (2026-12-24, ledger line of 13:03): default setting, no page open, 183 s without WiFi, longest gap 1.135 s, 0 gaps above 1.150 s, no restart. AC2 stays open, decided by the coordinator: the run on beta.823 (695 s, page open) had one gap of 1.193 s, and its cause is not known. Rest risk: the router refused the unit; an access point that is really off was not tested.

2026-12-26 otgw-docs, evidence opened and read back, #2 and #5 ticked at the request of the coordinator. Bench .76 (OTGW32), 2.0.0-beta.895+ede7828, default setting, web page open, 2026-12-25. The router refused the unit from 23:11:54 to 23:23:56; that counts as "access point switched off" by the words of Robert above ("Ja, blokkade telt (Recommended)"). By ping the unit was away from 23:11:57 to 23:29:08, 1031 s.
#2: longest gap between master frames 1.142 s, no gap above 1.150 s, 960 frames in a window of 1072 s that holds the whole outage. The run that failed on beta.823 (one gap of 1.193 s, 695 s, page open) was shorter; the cause of that gap was never found.
#5: loop gap 74 ms, equal before and after. Free heap 101648 B (median) before the outage and 103936 to 103984 B about 14 to 16 minutes into it; largest block 45040 B then. The lowest free heap (23520 B) and the smallest block (42996 B) since the start did not change during the outage. No restart, no crash log, settings equal.
Limits: the heap could be read back for 148 seconds of the outage only, the rest follows from the two lowest values that did not move. The device reports its last WiFi drop as 302 s: it counts from the last time it had joined the access point, after the block was gone (networkStuff.ino:125-137), so this does not contradict the 1031 s. An access point that is really off was not tested. The late return is TASK-3881.
Evidence: OTGW-field-data/bench-76/2026-12-25/router/b1.out and b1_after.out, ledger line of 23:30. Open: #8, the field signal. The task stays In Review.
<!-- SECTION:NOTES:END -->
