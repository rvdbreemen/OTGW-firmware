---
id: TASK-2916
title: WiFi supervisor does not act in the state associated, no keys, no IP
status: To Do
assignee: []
created_date: '2026-11-19T13:47:00Z'
updated_date: '2026-12-06T23:28:35Z'
labels:
  - wifi
  - needs-maintainer-ok
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1054000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found in TASK-2026 bench (09, .61 OTGW32 no PSRAM, BLE on, beta.391+ebc0cf9, 'H' heap hold 14:13:08-14:43:08, MQTT off, no REST). Evidence: OTGW-field-data/bench-otgw32/20261119-task2026-391/ (steps.log, tel.log, telnet.raw, router-log-61.txt, info-after.json, reboot_log-after.txt). Router log for 10:20:BA:21:B4:F8 over the day: 52 connected, 53 disconnected, 26 'unicast key exchange timeout' (4-way handshake), 9 'group key exchange timeout'; no DHCP between 14:13:56 and 14:43:08 (deassigned+assigned exactly at the hold timer release). Telnet unreachable 14:15:10-14:43:30. Unit drop_reason 16, last_reason 2 (AUTH_EXPIRE); two own disassocs (reason 8) 11 min apart; bootcount 1070 unchanged, no restart. Baseline outside a hold: 0 kicks. Code (dev 0f788017e): the dead-link check wifiLinkProbeTick() runs only in WIFI_IDLE (networkStuff.ino:964-971); arduino-esp32 3.3.5 sets WL_CONNECTED only on STA_GOT_IP (STA.cpp:175) and WL_IDLE_STATUS on STA_CONNECTED (STA.cpp:120), so while associated without keys/IP loopWifi never reaches IDLE and neither the dead-link escalation nor the TASK-2026 starved-heap counting (networkStuff.ino:821-834) applies. What does act: the Arduino core auto-reconnect (reason 15 reconnectable, STA.cpp:63, :156-163; setAutoReconnect(true) networkStuff.ino:458) and loopWifi: prerelease builds enter BETA AP fallback after 2 failed 30 s attempts (networkStuff.ino:982-987) and then retry every 5 min with a 30 s wait and WiFi.disconnect() (:1052-1072, the reason-8 disassocs), never restarting; release builds go to WIFI_FAILED after 10 attempts (~5 min) and restart (:990-994, :1037-1046). The AP fallback also starts a softAP (AP+STA) on a unit whose heap is already starved. Source research on why the handshakes fail under a starved heap: docs/diagnostics/task-2026-group-rekey-starved-heap.md (IDF 9bb7aa84fe: every rekey/handshake heap allocation visible in source is small; the drop path is in the closed WiFi driver; no cheap reservation). Open: decide whether 'associated, no IP for N minutes' should count toward the dead-link escalation, and whether the prerelease AP fallback should apply when the cause is a starved heap rather than a missing AP.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Decision recorded (Robert): which state 'associated without keys or IP' should trigger, and the prerelease vs release behaviour
- [ ] #2 A reproduction (the 'H' hold on a no-PSRAM unit) fails on the old code and recovers on the fix without waiting for the hold release
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 otgw-dev (finding while reading TASK-2911, no work): this is a different path from the unarmed dead-link check of TASK-2911. loopWifi() runs wifiLinkProbeTick() only in WIFI_IDLE (networkStuff.ino:971-978); associated without keys or IP never reaches WIFI_IDLE, so neither the dead-link escalation nor the starved-heap counting (:821-834) runs there. Prerelease builds then fall back to the AP and never restart; release builds go to WIFI_FAILED after 10 attempts and restart. TASK-2911 closed with no guard (decision 2026-12-04 22:00); one fix does not cover both.

2026-12-07 00:15 otgw-architect: Robert, interactive 2026-12-06 23:37 (option label picked in the question dialog, relayed verbatim by the coordinator at 00:03 from its log; no DM id), verbatim: 'B: alleen in prerelease (Aanbevolen)'. AC1 NOT ticked: the question text and its options were not relayed to me, so I cannot show that this answer also settles 'which state should trigger'; the coordinator holds the question text. TASK-2038 (ADR-330, Proposed) is ordered after this task (same loopWifi path).

2026-12-07 00:28 otgw-architect: AC1 TICKED. Question put to Robert by the coordinator (interactive 2026-12-06 23:36, relayed verbatim 00:29): 'De WiFi-supervisor doet niets in de toestand verbonden met AP, geen sleutels, geen IP (bewijs: een OTGW32 zonder PSRAM op de bench, 26 key-exchange-events in de routerlog). Moet de supervisor daar ingrijpen, en geldt dat ook in een release?' Options A act everywhere, B only in prerelease (observe and log in release), C do not act. Answer 23:37: 'B: alleen in prerelease (Aanbevolen)'. Settles both parts of AC1: the trigger state is associated without keys or IP; prerelease acts, release observes and logs. Open design detail for otgw-dev (not a Robert decision): how long the state must last before acting and which action (reconnect first, restart after).
<!-- SECTION:NOTES:END -->
