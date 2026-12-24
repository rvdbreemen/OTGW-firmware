---
id: TASK-3759
title: >-
  Clearing the stored WiFi must not crash the gateway (received packets still
  point to the removed WiFi interface)
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-23T14:10:34Z'
updated_date: '2026-12-24T08:22:34Z'
field_updated_at:
  content: '2026-12-24T08:22:34.002Z'
  status: '2026-12-24T08:22:34.002Z'
labels:
  - bug
  - wifi
  - crash
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3718000
workflow_history:
  - at: '2026-12-24T00:01:42Z'
    checked: {ac: [3, 4]}
  - at: '2026-12-23T20:38:09Z'
    from: To Do
    status: In Progress
  - at: '2026-12-24T08:22:34Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Clearing the stored WiFi (/ResetWireless) can crash a unit that runs on WiFi. Seen once, in one try, on a bench unit with beta.767 (RC1) on 2026-12-23 at 14:36:21: InstrFetchProhibited, PC 0, in the web task (AsyncClient::_recv, pbuf_free, esp_pbuf_free). One second earlier the log says "STA connect failed! 0x3014", which is ESP_ERR_WIFI_STOP_STATE: WiFi was stopping. The unit restarted, the WiFi was cleared and the setup network came up.

Robert, interactive 15:04 on 2026-12-23: "1. ja" to "Mag ik een taak maken om de crash bij het wissen van de wifi vóór RC2 op te lossen?"

Cause as read from the code, not yet proven by a test: resetWiFiSettings() (networkStuff.ino:280) takes the safe path only on the cable. On WiFi it calls WiFiManager::resetSettings() (2.0.17, WiFiManager.cpp:2636), which ends in WiFi.disconnect(true, true). That runs STA.end() (WiFiSTA.cpp:132), and with only the station on, WiFiGenericClass::mode() stops WiFi and destroys the station object (WiFiGeneric.cpp:516-523). Received data of an open connection still points to that object, and the web task frees it afterwards. The restart is deferred to the next loop pass, so the web task still runs. This is the class of TASK-3718. The automatic reconnect of the Arduino core stays on during the clear, which explains the 0x3014.

A board that needs a power cut (FSexplorer.ino:868) uses the same call and keeps running, so there the crash is worse: the restart after a panic can hang that board.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test on the real resetWiFiSettings(): on the old code received data points to a destroyed station object after the clear (red); with the fix that object stays (green), on WiFi, with the own access point open and on the cable
- [x] #2 The stored network is really erased in every one of these cases, also when the automatic reconnect runs at that moment; a failed erase gives one clear log line
- [x] #3 Bench on WiFi: at least 10 clears in a row, with open web, telnet and MQTT connections, without a panic; the number of runs, the reset reason and the crash log are in the notes
- [x] #4 Bench: after one real clear from the page the unit starts without a stored network and the setup network comes up
- [ ] #5 Field signal of a named public beta that carries the fix, read back and quoted in the notes
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Lane: TASK-3740, own commit, one build and one bench run together with TASK-3740.
1. Red host test on the real resetWiFiSettings(). Model of the Arduino core: the station object, received data that points to it, the automatic reconnect, and set_config that is refused while the station connects. Red on the code of beta.767.
2. Fix in resetWiFiSettings() (networkStuff.ino): one path for WiFi, own access point and cable. Automatic reconnect off, a stopped radio started, 500 ms for the start event and for the last answer (as WiFiManager does now), then WiFi.disconnect(false, true): it erases the stored network and leaves WiFi and its object alone. A refused erase is tried again a few times and then logged; the function returns the result. WiFiManager::resetSettings() is no longer used here. The call in startWiFi() at boot stays: no connection is open there.
3. FSexplorer.ino resetWirelessButton(): the answer follows the result. Board that needs a power cut: same call, WiFi stays on without a stored network, so MDNS.end() is not needed there any more.
4. Not changed: the deferred restart, the cable path of TASK-3718 (same call as now).
5. Proof: red and green host test with mutants, area tests, evaluate, build, static RAM. Bench (AC3, AC4): each clear needs new WiFi credentials, so bundle it with the erase round of Robert. AC5: field signal.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Bench (otgw-bench-tester, 2026-12-23, unit 2, OTGW32 without PSRAM on WiFi, bench-only build 2.0.0-beta.803+b68a1c9). A1, old clear: panic at the first clear, 20:34:32, the same four stack frames as the crash on 767. A2, repaired clear: 10 of 10 clears in a row without a panic, 20:41 to 20:45, with web, WebSocket, telnet and MQTT traffic; boot count stayed 17, crash log unchanged. An earlier A2 series does not count: my script did not reopen the WebSocket and telnet after the first clear.

AC4 bench (A3): in the A2 runs the bench build puts the network back itself, so the setup network was tested once, by Robert: Reset Wireless in the web page, then the WiFi filled in again through the setup network. Boot 17 to 19, last reset software reset, no new crash log entry. Not measured: how long the setup network took to appear. Not tested: with the own access point open, and on the cable (no unit with a cable). Ledger 2.0.0-beta.803-benchonly3740+b68a1c9.

Texts of AC2 and AC4 changed. Robert, DM 1585311756740460626, 16:02 on 2026-12-23: "2. ja, op beide." (relayed by the coordinator). Old AC2: "The stored network is really erased in every one of these cases, also when the automatic reconnect runs at that moment; a failed erase is logged and the page does not say that the WiFi was cleared". Old AC4: "Bench: after each clear the unit starts without a stored network and the setup network comes up". So a page that reports a failed erase is not part of this task; it stays a possible follow-up.

2026-12-23, otgw-dev. The test model gave reason 8 (ASSOC_LEAVE) when the router goes away. The Arduino core gives reason 200 (BEACON_TIMEOUT) there and reconnects; reason 8 belongs only to our own disconnect (arduino-esp32 3.3.5, STA.cpp:142-165). The model was corrected, the expectation was not changed to fit. The test for the first failure since boot starts with the router away, because after a lost connection that one retry is already used.

Host tests, tests/test_wifi_clear_3759.py, 2026-12-23 18:26 to 18:51. With the fix 9 of 9 pass. On the code before the fix 6 of 9 are red: a released station object is used, the network is still stored, or no result is reported. The two tests with the own access point open pass on the old code too, because there the core keeps the station object. Mutants: 5 of 5 seen. Two lines make no difference in the model: enableSTA and the wait of 500 ms.

Memory, 2026-12-23 20:45, map file and elf of a measuring build of 711108ea4 (TASK-3740 and this task, no bench code): static RAM 241,843 B, +0 against beta.767. RTC slow memory: 7,592 of 7,680 B used, 88 B free. Data with RTC_NOINIT_ATTR or RTC_DATA_ATTR counts there, and only the linker reports an overflow: the first link of bench build 803 failed with "region rtc_slow_seg overflowed by 16 bytes".

Bench, 2026-12-23, bench-only build 803 (b68a1c983) on an OTGW32 without PSRAM, results of the bench-tester, build ledger of 803. Old code path: a panic at the first clear, 20:34:32, with the same four frames as the crash on beta.767 (AsyncClient::_recv, pbuf_free, esp_pbuf_free). Fix: 20:41 to 20:45, 10 of 10 clears without a restart, boot count unchanged, 10 erased, 0 refused, 10 restored. Web, WebSocket and telnet delivered data in the seconds before each clear; MQTT is the own link of the unit. An earlier series of 10 without a restart does not count, because the test script did not open WebSocket and telnet again after the first clear. Limit: the bench code puts the WiFi back after 8 s, so the start without a stored network (AC4) is not shown by this run.

On dev since 2026-12-24 05:05: merge 5767d0732, build commit d3835bb90, beta.787. Flash zip posted in #alpha-testing, message 1585509039700447413. An alpha build is not the named public beta that the field criterion asks for.

The bench runs of #3 and #4 were made on the bench-only build 803 with the same repair, not on 787.

#1 "Host test on the real resetWiFiSettings() ...": 9 of 9 on the fix; 6 of 9 red on the old code (2026-12-23, 18:26 to 18:51). The two cases with the own access point open pass on the old code too: there the core keeps the station object.

#2 "The stored network is really erased ...": in the same 9 tests: on WiFi, access point open, cable, automatic reconnect during the clear (test_automatic_reconnect_does_not_write_the_old_network_back), and one log line when the erase keeps failing (test_an_erase_that_keeps_failing_is_reported).

#5 stays open: field signal of a public beta.
<!-- SECTION:NOTES:END -->
