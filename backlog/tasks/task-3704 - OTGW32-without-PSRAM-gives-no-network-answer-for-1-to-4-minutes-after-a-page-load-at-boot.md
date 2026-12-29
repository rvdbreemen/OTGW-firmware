---
id: TASK-3704
title: >-
  OTGW32 without PSRAM gives no network answer for 1 to 4 minutes after a page
  load at boot
status: In Progress
assignee:
  - '@otgw-heap'
created_date: '2026-12-22T09:01:58Z'
updated_date: '2026-12-29T19:43:56Z'
field_updated_at:
  status: '2026-12-27T00:30:25.135Z'
  assignee: '2026-12-27T00:30:25.135Z'
  content: '2026-12-29T19:43:56.385Z'
labels: []
milestone: m-4
dependencies: []
priority: high
ordinal: 3680000
workflow_history:
  - at: '2026-12-27T00:26:27Z'
    checked: {ac: [2, 3, 4]}
  - at: '2026-12-27T00:30:25Z'
    from: To Do
    status: In Progress
  - at: '2026-12-28T19:28:36Z'
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench unit .76, beta.723, 2026-12-22. After heavy page load in the first minute the unit answers nothing, not even ping, for 1 to 4 minutes. The main loop keeps running (longest loop gap 590 ms), no crash, no restart. The long outages end when the access point drops the unit with reason 16 (GROUP_KEY_UPDATE_TIMEOUT); it joins again within 2 s and works.

The MQTT gate patch is not the cause: 723 does not contain it. The MQTT task does not claim to fix this.

Facts from the key T run (bench-76/gate726/K723_*): 2 boots, both silent for 70 s or more, ping unanswered in both. Only b2 has the heap per second: during the part that was kept, free heap was at least 24288 B and the largest block at least 7664 B; in the last 60 silent seconds free heap was at least 32880 B. By the limits fixed before the run this is HEALTHY: the outage goes on with enough memory, and the fault is below TCP.

Limits of this evidence: judged on one boot (n=1). The first 39 s of the silence are missing, so low memory as the trigger at the start is not excluded; the lowest free heap of those boots was 1712 and 1156 B. Key T came about 35 s after the return instead of within 10 s.

Earlier boots and the full reasoning: OTGW-field-data/_comms/task-3200-gate/draft-task-outage-723.md.

Open questions:
1. Does this reopen the link with TASK-3628 (Ethernet hang)? It was refuted on the heap values, but here the unit is silent with 24 kB or more free. The same cause is not shown either.
2. What was the WiFi and lwIP state during the silence? The heartbeat planned for TASK-3628 AC2 would show it here too, so one diagnostic build can serve both.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A capture names the layer that stops: WiFi driver, tcpip task or memory shortage, with the state per second from the start of the silence
- [x] #2 The outage is reproduced with a fixed load script, and a control series without page load is reported next to it
- [x] #3 After the fix the same load gives no silence of 10 s or longer in at least 5 boots; the old build shows it in the same series
- [x] #4 The notes say whether TASK-3628 has the same cause, with the evidence
- [ ] #5 Fix: a board without PSRAM has no 1 to 4 minutes of network silence after a page load: the layer that stops is named with state per second, and after the fix the same load gives no silence of 10 s or longer in at least 5 boots with the old build showing it in the same series.
- [ ] #6 The notes say whether TASK-3628 has the same cause, with the evidence.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Idea, not for B2 (otgw-dev-2, 2026-12-22): restEffectiveInflightCap() (restAPI.ino) always admits one REST request when none runs, whatever the free heap is (ADR-300). It could answer 503 when the heap is short and a file is being sent. The gain is not measured. In S731_b2 (beta.731, unit .76, lowest free heap 1160 B) the lowest loop sample showed 3204 B free, 1 REST request, 9 TCP connections and 0 files, so this rule might not have helped there. A change needs a decision on ADR-300. Source: OTGW-field-data/bench-76/gate726/S731_b2_devinfo.json.

2026-12-22, otgw-architect: packet capture on the laptop, beta.723 on .76, three heavy page load boots, two silences. Result: the main question (is sending or receiving stuck?) is NOT answered. The ARP filter recorded nothing, also not in the control without load and not after normal restarts, when ARP must have worked. So the control failed, and the missing ARP frames prove nothing. The capture also misses about half of the pings that were answered.

What the capture and the ping log do show: at the start of each silence one ping request was recorded, then none, while the ping program kept trying (boot 1: 36 lost, all timed out; boot 3: 49 timed out and 9 unreachable, reported by the laptop side, not by the unit). So the laptop stopped sending. Reading, not shown: it could no longer resolve the address of the unit.

WiFi drops, read from all logs of 22 December on .76: ten different drops between 08:22 and 15:37, on 723 and 731, all with reason 16 (group key update timeout), and all on one raster of 300 s, within 2 s. No drop off the raster was found. In the known silences the drop ends the silence. They started 12 to 257 s earlier. Between renewals without a silence there is no drop: 22 renewals in a row passed after 09:47:32.

Consequences. The renewal of the group key does not start the silence, it ends it. The length of a silence says only how long it took until the next renewal, at most about 300 s. A silence just before a renewal looks short: A1_731_b7, a normal load boot, has a telnet gap of 12 s that ends with the same drop. Such boots were not counted as silent before. The 300 s is derived from these times, not read from the access point.

Laptop: very unlikely as the cause, because the drop is an exchange between access point and unit only. Espressif says of reason 16 that the station reports it when it is received from the AP (ESP-IDF 5.5.1, Wi-Fi Driver, Wi-Fi Reason Code). So at the end of the silence the unit still received a management frame, while the key exchange, which travels as data frames, failed.

Buffers in our build (Arduino core, WiFiGeneric.cpp, wifiLowLevelInit): 4 static receive buffers, at most 32 dynamic receive buffers and at most 32 dynamic transmit buffers, both from the heap. Management frames have their own fixed buffers (sdkconfig ESP_WIFI_STATIC_RX_MGMT_BUFFER). So a unit can lose data frames and still receive management frames. Not shown: that this happens here. A plain lack of memory does not explain it alone, because in T731_b2 and K723_b2 the silence went on after memory had come back.

Next measurement, proposal for a bench-only build: count per second in the existing ring of telnet key T the frames that lwIP receives from WiFi, the frames that the WiFi driver accepts, and the frames that it refuses. Read it after the silence. No administrator rights and no capture needed.

Lead from one boot, not a cause (otgw-architect, 2026-12-22 evening, existing logs only). T731_b2 (beta.731, unit .76, key T, one sample per second): the last answered ping was at uptime 199 s. From 203 to 213 s the active connections rose from 4 to 11 and the connections on port 80 with unconfirmed data from 1 to 6, while active plus TIME_WAIT stayed at 16 from 208 to 226 s, the lwIP limit in our build (CONFIG_LWIP_MAX_ACTIVE_TCP=16). They disappeared from 227 to 234 s, about 20 s after they came, which is the time lwIP waits for a half-open connection (TCP_SYN_RCVD_TIMEOUT, tcp_priv.h:131).

Reading: at the start of this silence the unit still received, and what it sent did not arrive. That one fault would fit the lost pings, a laptop that stops sending (its address question gets no answer) and the failed group key exchange at the end. Limits: one boot; 'half-open' is derived from the 20 s, not read; the only other ring (K723_b2) misses its first 39 s. Not known: whether the frames stay in the driver, get lost in the air or stop at the access point. The counter image (fa3da7f13) must decide that. Its reading rules were corrected before the first run: an early window for receiving, a late window for sending.

2026-12-23, otgw-dev-2, checked by otgw-architect: TASK-1162 (archived, October) measured a silence with the same signature on the OTGW32 under a storm of requests: nothing arrived for 165 s, allocations of 2312 B kept failing, 23.6 kB stood still in the send queues, and it ended with a WiFi drop, reason 16, after which the memory was back. ADR-188 and ADR-189 came from it and are in the firmware that still shows the silence. It is not a proven same cause: in T731_b2 there was 34.8 kB free with a largest block of 9.7 kB in the last 28 s, and the unit was still silent. That block is larger than the 7668 B RTC block, so it is normal memory.

2026-12-23, coordinator: the counter image gets three more fields before it runs: largest DRAM block, failed allocations, bytes in the send queues. Beta 799 as built is not run.

2026-12-22 bench-tester: the WLAN-AutoConfig log of the laptop shows no disconnect between 15:22 and 15:40 (0 events 8000-8003 and 11004-11006, 0 from Netwtw10). So a WiFi reconnect of the laptop does not explain the silences of the OTGW32 bench unit in those runs. For comparison: at 17:04:48 and 17:06:21 the laptop did disconnect, and that gave a gap of 100 s towards the Classic S3 bench unit.

2026-12-24 (otgw-dev-2), measure of the silence, changed before the first run and approved by the coordinator; the limits of 10 s and 60 s and the verdict table stay the same. Silence is the longest time without any HTTP code in the health log (one request per second, 1 s timeout; the end of the boot counts). The reason: longest_no_answer_s counted one lost connection of 12 s as silence while the unit answered other requests. That number and the requests without a connection are still reported next to it. Checked on logs of beta.723 of 22 December: the long silences stay long (121.8, 149.4, 155.0 and 168.0 s).

2026-12-24: stable waits for a field signal: a public beta with this code and a signal read back from a gateway without extra memory. Robert, interactive in the coordinator session, answer received 08:52 on 2026-12-24: "Wacht op veldteken (Recommended)". AC3 is not ticked: on 24 December, 04:31, a second OTGW32 was silent for 47 s on beta.783 under the same load.

2026-12-24 otgw-heap: an earlier case that looks like this one, NOT PROVEN TO BE THE SAME. On 2026-12-17 the OTGW32 without PSRAM on the bench (.76) ran test build beta.643 (84a0365, the diagnostic latch of TASK-3499, never on dev). It gave no answer from 15:04:52 to about 15:07:50, about 3 minutes, 46 minutes after its start, and came back without a restart (boot counter unchanged) at a short WiFi drop. The lowest free heap in that hour was 1028 B. Source: the bench result in the notes of TASK-3499. Differences: this was not shortly after a start, the extra 100 ms timer of that build was not ruled out, and a burst of 4 requests at a time started at 15:04:53, so which came first is not known.

2026-12-24 otgw-heap: deep short falls of the free heap on the same unit, for comparison. beta.641: 712 and 696 B, no restart, the counter hd_rest_503 went from 0 to 1 around the second fall. beta.823: hd_min_free_heap 908 B (a sum of the lowest points per memory region, the loop itself read 11468 B), no restart, hd_rest_503 stayed 0, moment and cause unknown. Whether such a fall can cause a silence is not known. Sources: OTGW-field-data/bench-76/idle_hdmin_641_20261217/ and bench-76/823/low_heap_908.md.

2026-12-25 otgw-heap, measured by the bench-tester: a load that gave the silence in 4 of 5 runs. Unit .76 (OTGW32, no PSRAM, WiFi), beta.861+a71e7f4, part B of TASK-3235. Each run: 8 clients for 60 s with restcap 2, and after 5 s the deep memory hold (telnet key K), which releases itself after 120 s. Time from the release of the memory until telnet was back: 2, 134, 86, 93 and 87 s. No restart, no crash log.

In the four silent runs the WiFi drop came 4 to 8 s before telnet was back, each time with reason 16 (GROUP_KEY_UPDATE_TIMEOUT). The four drops, calculated from the status screen ("4 s ago"), were at about 07:51:58, 07:56:58, 08:01:58 and 08:06:58: the same 300 s rhythm as on 22 December. No drop was seen at rest or after the last load. In the run without a silence the unit was back before the next renewal.

The memory was free again during these silences, so this fits the earlier finding that a lack of memory does not explain why the silence lasts. Not known: which layer stood still, and whether the hold or the web load starts it. The per-second record (key T, 240 s) was not read in time. In the comparison on beta.855 it is read right after each return.

The signature is older than 861 (723, 731, 783). Whether 861 gives it more often is being compared with beta.855 today; the result follows. A repair can be tested with this load. Start each load 45 to 95 s after a renewal: otherwise the renewal can fall inside the memory hold and hide the silence.

Sources: OTGW-field-data/bench-76/2026-12-25/run_b.out and b3235.py. The telnet log next to it holds network data: do not share it.

2026-12-25 otgw-heap, comparison on beta.855+3ede088, same unit, same access point, same load, five runs without a restart: silent in 2 of 5 (134 and 86 s), back within 2 to 5 s in 3 of 5. By the rule fixed before the run, beta.861 did not bring the silence. 4 of 5 on 861 against 2 of 5 on 855 is too small a number to say that 861 gives it more often or not. The ping of every 2 s ran only on 855; it got no answer during the silences, so the unit was gone from the network, not only telnet and the web page.

Per-second record (key T) of the two silent runs: after the memory was released, free heap was 90 to 102 kB with a largest block of 27.6 and 31.7 kB until the end of the silence. The number of TCP connections stayed exactly the same the whole time (3 in one run, 6 in the other), while the laptop kept trying to connect. So no new connection request reached lwIP. This does not show whether the unit received nothing, or whether the laptop had lost its address and sent nothing. In both runs all connections disappeared at the WiFi drop.

A second finding, in the three runs without a drop: 7 connections stayed open, 4 of them on port 80 with data that the other side never confirmed, until at least 3.5 minutes after the load. Free memory was 7.7 to 10.2 kB lower than at rest in that time. In a silent run the drop removed 6 connections and 8.1 kB came free at that second. So the memory is held by the remains of broken web connections; it did not grow per run. How long they stay without a drop was not measured. On 861 the only run without a drop shows the same direction (2.9 kB lower), but there was no key T reading there.

Sources: OTGW-field-data/bench-76/2026-12-25/run_855.out, ping_855.log and s855.py. The telnet log next to them holds network data: do not share it.

2026-12-27, bench, an OTGW32 without PSRAM on WiFi, same load script on both builds. Old build beta.723+35c7628 (part G): 1 start, silent for 135.2 s, from 23.9 s after the start; ping gone from 00:14:49 to 00:17:04; lowest free heap 844 B; no restart, no crash log. RC3 2.0.0-beta.999+e3f3b88 (part A): 10 starts, longest silence 1.1 to 1.2 s, lowest free heap 64732 B. Control on RC3 without page or load (part B): 5 starts, longest silence 1.0 to 1.1 s, lowest free heap 100412 B. So starts with a silence of 10 s or longer: 1 of 1 before, 0 of 10 after.

Limits of this series: one start on 723, with one WiFi loss in that same start; only the app of 723 was installed, on the file system of RC3; one unit. The cause of the silence is not proven: no measurement names the layer that stops. The lowest free heap is much higher on RC3, but that the memory is the cause is a reading, not a measurement. No field signal is part of this.

Evidence: OTGW-field-data/bench-76/2026-12-26/rc3 (ab13.out, part2.out, part3.out, g.out, folders A, B, G, ping76.log) and the ledger _builds/2.0.0-beta.999+e3f3b88.md.

Same cause as TASK-3628? Not shown, and the two look different. TASK-3628: OTGW32 on a network cable, all network services stop at once with a healthy heap, and the unit does not come back by itself. TASK-3704: WiFi, during a heavy page load with very little free memory at the start, and it ended by itself, in the known cases at a WiFi drop with reason 16. The cause is unknown in both, so a shared cause is not ruled out either. TASK-3628 has no reproduction and no measurement of the layer (its criteria 2 and 3 are open). Source: notes of both tasks, read on 2026-12-27.

Asked by otgw-heap, agreed by the coordinator (2026-12-27, 00:20); otgw-docs compared the figures with the raw files.

Robert, interactive in the coordinator session, 2026-12-27, 08:49, to the question what to do when no signal from the field comes (testers were asked at 08:04): "Ontheffen (Recommended)". The option said: stable may go on with the bench evidence, a line at the known issues and a follow-up task. The waiver holds only when no signal comes, so nothing is ticked and no waiver line is written yet. When it is used: criterion 1 (the layer that stops) stays unproven, the known issue stays in the notes of 2.0.0 and the follow-up task looks for the cause.

2026-12-27, a report from a tester that may belong here, NOT PROVEN TO BE THE SAME (#beta-testing 1586684657217314919). An Original OTGW with an ESP32-S3 module on beta.861 could not be reached for about 2 minutes, by Home Assistant and by the web page. No restart, heating went on, free heap about 96 kB in the hourly figures before and after. Like this task: silent for minutes, then back without a restart, with enough memory. Different: another board, and no page load shortly after a start is mentioned. The tester has not ruled out their own WiFi, and there is no capture. The gateway runs RC4 since then, so it is not a field signal for RC4 yet and it ticks nothing.

2.0.0 gate 2026-12-28 (otgw-docs): In Progress, only AC #1 open. Code in RC5/1044: none for the cause; the silence is in the Known issues of the RC5 and 2.0.0 notes. Class c (the layer that stops is not named; investigation) and d (gate decision). Recommended: keep the Known issue for 2.0.0 and move this task to 2.0.1, or Robert waives AC #1. Owner otgw-heap. See OTGW-field-data/_comms/2.0.0_gate_decision_sheet_2026-12-28.md.

Waivers after Robert's answer, DM 1587189956592279563, 2026-12-28 ~20:25 (laptop clock), verbatim: "Yes, waive these issues and move to 2.0.1". Waived for 2.0.0: AC #1. Risk that stays: an OTGW32 without PSRAM can be silent for 1 to 4 minutes after a page load near a start; the cause is unknown. Follow-up: 2.0.1 (this task in milestone 2.0.1).

Waiver AC1 (Robert, DM 1587189956592279563): "Yes, waive these issues and move to 2.0.1" for "A capture names the layer that stops: WiFi driver, tcpip task or memory shortage, with the state per second from the start of the silence"

2026-12-29 otgw-docs re-scope for 2.0.1: the ticked ACs above were waived FOR 2.0.0 and deferred to 2.0.1 (Robert, DM 1587189956592279563 / interactive 22:30: waived for 2.0.0 and moved to 2.0.1); the fix is required in 2.0.1 (Robert 2026-12-29: fix all tasks in this release). New explicit fix ACs added below; the old waived ACs stay ticked with the waiver text.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.
<!-- SECTION:NOTES:END -->
