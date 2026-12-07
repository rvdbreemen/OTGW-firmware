---
id: TASK-3325
title: >-
  Field report: unit unreachable after hours on beta.574+46af8c8 (marceld91d,
  two network gaps while the loop kept running)
status: To Do
assignee: []
created_date: '2026-12-07T19:32:30Z'
updated_date: '2026-12-07T21:00:39Z'
labels:
  - field-report
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1292000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Field report from tester marceld91d: the unit became unreachable after hours on 2.0.0-beta.574+46af8c8 (flashed OTA 15:50 UTC), twice, while the control loop kept running. Facts only, no cause. Capture: OTGW-field-data\_comms\marceld91d_2026-12-07\20261207-155102-upload.zip. Times are UTC unless marked local (telnet.log clock, UTC+1).

Gap 1: last unit telnet line 17:24:37 (H17/telnet.log:13459), last MQTT publish 17:24:35.6, MQTT LWT offline 17:26:06.9, telnet back 17:32:05 (449 s). The unit recovered by itself: telnet shows 'Drop: 6 s ago, down 4 s, reason 8 ASSOC_LEAVE, self: dead-link check'; H17/telnet.log:14475 'WiFi: gateway answers again, dead-link check reset'. Gap 2: from 19:03:46.085 (H19/telnet.log:2241 is the last unit line), last MQTT 19:03:45.775, LWT offline 19:05:18.9; the capture tool's device-state-stop (19:10-19:11) got 'No route to host' for the first ~21 requests (lines 3-25) and HTTP 200 later; the end of the gap is not in the telnet log. Gap 2 is not in gaps.log (only gap 1).

The unit kept running: graph history has a 120 s sample from 15:50:50 to 19:08:50 with no gap over 150 s (3 CSVs); reboot_log last entry 16:50:51 local, no new boot; uptime 03:10 at 19:01.

Both gaps began 0 to 1 s after a browser load of GET /i18n/nl.json (H17:13459, H19:2239). Three such loads in 3.3 h, one survived (H16:23984, local 17:40:33); 15 WebSocket connects in the capture.

Heap (telnet samples only): 10-minute buckets flat, average 24.0 to 25.8 kB, minimum 14.5 to 22 kB, largest block floor 7668. Exception: the last line before gap 2 shows 7648|6132 at 20:03:46.034 local and a second low sample at .085 (H19:2240-2241), right after a WebSocket connect from the web UI. Watermark min_free 3928 at 16:51 and 2972 at 17:51 and 18:51 UTC; hd_dip snapshot identical at 17:51 and 18:51: free 5996, largest block 6644. 'Heap flat' holds for the telnet samples only, not for the instants between them (second reader, otgw-architect).

REST: 1192 GETs in H15 to H19. 503 answers: H15 51 of 247, H16 282 of 632, H17 58 of 143, H18 3 of 161, H19 0 of 9. Peaks per minute (local): 74 (16:51), 62 (16:59), 58 (17:21), 50 (17:01), so in H15/H16 and not right before the gaps. The device/info poll every 30 s answered 503 before gap 1 (H17:13042, :13330) and 200 before gap 2 (H19:1828, :2092); device/info 503 'low heap' also at 15:51 and 16:51 UTC. Reservation: part of the 503 answers can be the REST gate (ADR-300, at most 4 in flight) caused by the capture tool's own pollers plus an open web UI; the reason text per line has not been checked. 'min_free 2972 and 282 x 503 in the same hour 16:51 to 17:51 UTC' is an observation, not a cause.

Remote telemetry: 514 connects at 16:51, 1029 at 17:51, 1512 at 18:51; TLS resumed 0, full handshake 1618 at 19:03:40 (H19/telnet.log:2184). The analyst estimates about 8 full TLS handshakes per minute; this is being read a second time by otgw-poc-dev and is NOT yet a fact.

Tester: ping was impossible before the restart (Ubiquiti network); the version in the header was not filled in; the tester stopped the capture before restarting the unit.

Related, without claiming the same cause: TASK-3024 and TASK-3324.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Cause established with evidence from the capture or a reproduction
- [ ] #2 Fix, or an explicit decision with its reason
- [ ] #3 A red run on the old code and a green run on the fix
- [ ] #4 The tester's feedback after the restart is read and noted
- [ ] #5 REST 503 counts attributed to their source (capture pollers, web UI, telemetry) with evidence
- [ ] #6 Bench job done and its outcome noted: capture flags on and off, WebSocket plus page loads, heap and pcb snapshots every 10 s
- [ ] #7 WiFi quality of the unit assessed: RSSI (with unit stated), access point distance, ARP and ICMP behaviour without a web UI open; packet loss measured with ping from a wired device while the unit is close to the access point, and compared with the tester's loss at the current position
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 20:3x otgw-docs, source: second reading by otgw-poc-dev (code = origin/dev 1a365aceb), relayed by the coordinator at 20:33; not re-opened by otgw-docs. FACTS: every telemetry upload opens its own connection (RemoteTelemetryDevice.h:1163, stop :1209); connects 1512 at the 18:51 snapshot, sent 1503, connect_fails 4. A record closes every 60 s (RemoteTelemetryDevice.h:226) or when a section buffer is full (RemoteTelemetryCodec.h:407-409; debug section 1792 B at :411); records are about 2 to 2.6 kB, one every 6 to 7 s in H17. All debug flags are on in the capture tool's device-state-start (otmsg, restapi, mqtt, sensors, sat, otdirect, satble, mqttgate, ntp, pace*). 'TLS resumed 0, full 1618' was expected: the ticket path is compiled out in esp32-combo. 13.8 kB equals remoteTelemetryHeapLow 13836. hd_dip: timewait 9, tx_pcbs 4, tx_bytes 5888, free 5996, largest block 6644. The telemetry connect heap gate is free >= 12288 and largest block >= 4096 (RemoteTelemetryHeapGate.h:7-8); there is no mutual exclusion with the WebSocket accept (webSocketStuff.ino:395-402, refuses only below 5120). Dead-link check: 1 probe per minute, 8 dead in a row before action (networkStuff.ino:~595-700, :896-915); gap 1 healed after 449 s, which fits about 8 probes.

HYPOTHESES, not measured: (1) the capture tool turns debug flags on, they fill the debug section in about 7 s, so about 8.6 connects per minute; with normal flags about 1 per minute is expected. (2) Hypothesis A: a WebSocket client plus a running TLS handshake pushes free heap to 3 to 6 kB, lwIP gets no pbufs for ARP, ICMP or TCP, and the unit does not answer ping while the loop runs. Not proven: no lwIP counter from the gaps exists.

Tester remark: 'about 19.30 local' does not match the capture gaps (gap 2 starts 20:03:46 local), so there may be a third gap without capture. Related, cause not claimed: TASK-3024, TASK-3324. Analyst notes: scratchpad notes_marceld91d_574.md of the analyst session; second readings by otgw-architect (heap flat holds for telnet samples only; REST counts, 20:28) and otgw-poc-dev (above).

2026-12-07 20:4x otgw-docs, tester input (not a decision), quoted verbatim from #beta-testing, marceld91d, message 1579582433634947286 (2026-12-07 19:36:39 UTC): "I did from another computer the ping and the request to  http://<unit-ip>/api/v2/device/info it gave initially me status 503 initially, later I got a timeout, all before I executed the powercycle. I use a unifi router and access points, which works flawless. There was no webui open. I have telemetry open and the capture was running (could that cause loads of traffic?). AFter the powercycle, the OTGW show a low responsiveness (takes ages to built up the SAT for example), seems that there is a shortage on memory. Can I clear some cache somewhere?"

Earlier answer of the same tester (message 1579579796139016354, 19:26:10 UTC): "1: tried to reach over the network, 2: ubiquiti, worked flawless before, no interrupts, 3: I was not able to ping OTGW prior the restart, I was able to ping after restart. 4. I stopped the capture before restarting". Observation, no conclusion: the tester says no web UI was open, while the capture holds GET /i18n/nl.json loads and 15 WebSocket connects (the source of those page loads is not established: browser, capture tool or another client). BlueFlame replied at 19:37:57 UTC (1579582762845872221) that the capture switches debug flags on, that this may add load towards the remote data feature, that this is not yet known to contribute, and that the cause of the low-memory answers is not established.

2026-12-07 20:5x otgw-docs, tester-supplied evidence (#beta-testing, marceld91d, message 1579584167400972378, 2026-12-07 19:43:32 UTC; three screenshots in OTGW-field-data/_comms/marceld91d_2026-12-07/1579584167400972378_1..3_image.png, opened and read by otgw-docs; the unit's LAN address is written 192.168.x.x here and is not to be repeated in public). Time base is the clock shown in the screenshot, not the capture; the relation to the capture gaps is NOT established. Tester words: "I don't think you get much out of it. There is only no webui open and this is the ping responses and is far from what I should expect. the second ping response is with an webui open. Addiotnally, the screenshot is the json coming from the request on health."

What the screenshots show. (1) GET /api/v2/health answered status 503, message 'Server busy: too many concurrent requests, please retry'. (2) Ping from a Linux host to 192.168.x.x, shell clock 'Mon Dec 7 19:1x:21 UTC 2026' (minutes partly cut off, about 19:18, after both capture gaps and probably after the power cycle), no web UI open: 9 sent, 5 received, 44.4 % loss; replies seen 90.8, 112, 131, 269, 150 ms; rtt min/avg/max/mdev 90.837/150.519/268.669/62.264 ms. (3) Second ping run, web UI open: 9 of 9 answered, 2274, 1796, 772, 371, 692, 217, 412, 668, 180 ms. Observation, not a cause: loss and latency of this size are far above normal for a unit on a LAN; whether they come from WiFi quality, memory pressure or load is not established. The 503 text is the REST gate (ADR-300, at most 4 in flight) or another busy answer; which one was not checked.

2026-12-07 20:5x otgw-docs, tester-supplied evidence (#beta-testing, marceld91d, message 1579586179119185960, 2026-12-07 19:51:32 UTC; screenshot OTGW-field-data/_comms/marceld91d_2026-12-07/1579586179119185960_1_image.png, opened and read by otgw-docs; addresses written 192.168.x.x). Quoted verbatim: "a) a virtual machine, which pings to 8.8.8.8 in a few ms (2 to 3). b) I use mqtt to communicate to HA, I push Toutside and the Room temperature through mqtt to OTGW. c. about -70, d: see attached". This answers four questions of BlueFlame (message 1579584907804418170, 19:46:29 UTC): a) 192.168.x.x (the pinging host) is a virtual machine with 2 to 3 ms to 8.8.8.8; b) Home Assistant talks to the unit over MQTT and the tester pushes outside and room temperature to the OTGW through MQTT (the frequency is not stated); c) WiFi signal 'about -70' (unit not stated, dBm assumed; distance to the access point not stated; BlueFlame asked for it at 19:54:22 UTC, message 1579586893203644510); d) ping after the power cycle.

Ping after the power cycle, as the screenshot shows (time base: screenshot, relation to the capture gaps NOT established; wired or WiFi connection of the pinging VM not stated): first run 14 sent, 9 received, 35.7143 % loss, time 13196 ms, rtt min/avg/max/mdev 57.040/235.778/558.033/139.486 ms. Second run (stopped by hand): replies for icmp_seq 1 to 8, 10 and 11 (10 replies, seq 9 missing), times 167, 93.0, 129, 30.0, 153, 80.5, 512, 125, 34.7, 157 ms. Note: the coordinator's relay said '11 replies'; the screenshot shows 10 replies up to seq 11.

HYPOTHESES so far, all unmeasured: H1 telemetry connects driven by debug flags (about 8.6 per minute); H2 WebSocket client plus a running TLS handshake pushes heap to 3 to 6 kB and lwIP gets no pbufs (this is the 'Hypothesis A' of otgw-poc-dev); H3 REST gate load (ADR-300) from capture pollers plus web UI; H4 WiFi link quality (RSSI about -70, packet loss also without a web UI open). The numbering H1 to H3 was set by the coordinator's relay, not by a source file; no hypothesis is preferred.

Host simulation (otgw-poc-dev, 2026-12-07, no firmware change): the capture's debug lines fed as raw line items into the real rtel::Recorder (tests/remote_telemetry_harness.cpp) give 28-34 records/min with and without the 60 s timer (difference under 2 percent), so record closes are driven by the full debug section (1792 B), not by the timer. Observed in the capture: 8.6 records/min, median interval 6.8 s, 2 of 1476 intervals at least 55 s.

That is 3.3 to 3.9 times above the observed rate. HYPOTHESIS, not simulated: most lines are stored as tokens (dbgPrintfTokens), which are smaller than raw text. Consequence for bench run B: one record per minute needs a recorded debug stream under about 30 B/s; with all flags on it is about 264 B/s, so run B must show roughly 9 times less recorded debug. Result files are local only (OTGW-field-data/_comms/telemetry_connsim_2026-12-07).

2026-12-07 21:5x otgw-docs, bench facts relayed by the coordinator (bench-tester, 7 Dec 2026; numbers as relayed, not re-measured by me). A ESP32-S3 unit (OTGW Classic with S3, image P fa4b7ba6 based on 2.0.0-beta.578, wsgate off) loses WiFi about every 5 minutes: 15 drops in 75 min, reasons GROUP_KEY_UPDATE_TIMEOUT and AUTH_EXPIRE, RSSI -62 dBm, channel 1. During a drop it answers neither REST nor telnet and ping also drops; it recovers without a reboot (bootcount unchanged). A second unit (OTGW32, 2.0.0-beta.577+ed0a2f4) on the same channel had 0 drops in 28 min (RSSI -68). The difference could also be explained by: different hardware (Classic with S3 module versus OTGW32), a different image (P versus 577), 75 versus 28 min of observation, n = 2 and no repeat. Reading: an indication for H4 (WiFi quality), not a cause; a group key rekey by the access point is a hypothesis, not shown. No BSSID, access point model or LAN address recorded here.
<!-- SECTION:NOTES:END -->
