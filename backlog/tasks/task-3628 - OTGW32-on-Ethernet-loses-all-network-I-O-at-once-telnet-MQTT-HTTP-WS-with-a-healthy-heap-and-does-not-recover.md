---
id: TASK-3628
title: >-
  OTGW32 on Ethernet loses all network I/O at once (telnet, MQTT, HTTP, WS) with
  a healthy heap and does not recover
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-21T09:40:02Z'
updated_date: '2026-12-21T14:55:25Z'
labels:
  - bug
  - ethernet
  - network
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3621000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Tester capture 2026-12-21, fw 642 (2.0.0-beta.642+cac1f86), OTGW32 on Ethernet, OT-Direct master, SAT on. At 08:28:11.70 local the telnet stream ends mid SAT MQTT publish burst with no warning; otframes and MQTT end in the same second; broker LWT offline about 90 s later (keepalive timeout, inference: session went silent without close); every REST snapshot after that times out. Health snapshots every 5 min before the hang are flat: freeheap 75-79 kB, maxfreeblock 31732, hd_tcp_active_pcbs 3, hd_rest_inflight_hwm 4, hd_mqtt_queue_hwm 6, hd_max_loop_gap_ms 1429, hd_rest_503 0. hd_min_free_heap since boot is 8436 B (dip before the capture window). Tester reports the SAT loop kept running and no reboot (power-on reset only after a manual power cycle); a previous hang came after about 14h40m uptime, this one after about 11h20m. Not established: whether the OT engine kept running (all logs travel over the same network), the cause. Inference, not proven: all services drop in the same ms with a healthy heap, which points at the shared path (W5500 SPI driver or the lwIP tcpip task) rather than REST or heap exhaustion. Owner: none yet; the OTGW32 bench slot is with otgw-dev, busy with epic 3622.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A capture or remote telemetry field row on 686 or newer shows whether the hang still occurs
- [ ] #2 The hang is localised to one layer with evidence: serial (USB CDC) log during the hang, ping/ARP reply of the unit during the hang, or a device/info counter for the ETH driver or tcpip task
- [ ] #3 Fix, if any, is proven by the same reproduction failing on the old build and passing on the fix
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
FACTS 2026-12-21. The cause of the 08:28 hang in the tester capture (fw 642) is UNKNOWN; 'SAT kept running' is the tester's observation and is not in the capture. No rx counter is readable in this build (CONFIG_LWIP_STATS not set, prebuilt libs sdkconfig:2695), so the design is witnesses plus a gateway probe (coordinator), written up as ADR-364 (Proposed; Robert chose option A for the numbers by DM 1584541320339525734: the WiFi values, one code path; he has not accepted the ADR, so NO recovery code). Known blind spot, equal to WiFi today: a gateway that answers while the broker is dead is not caught. Proof limit: host tests only; hardware proof needs the tester's cabled unit, and the U2 record is what we ask him to send after the next hang.

U1a done locally 2026-12-21 (networkStuff.ino): pure extraction of the dead-link rules into [link-dead-rule:start..end]: linkDeadDecide() (armed, 8 dead probes, witness hold, cap 3, one capped step per 15 min, first step then restart), linkProbeUnrunnableCountsDead() (ADR-258), linkStreakResetsOnReconnect() (ADR-261). The WiFi supervisor calls them; same constants, no copy. ADR-330 is not in the code and is not part of U1 (TASK-2038, 2.1.0; coordinator decision). Evidence: tests/test_link_dead_rule_3628.py on the real block: OLD code FAILED (failures=18, the block did not exist); now Ran 18 OK, 8 mutants red (the quiet-unit mutant included). tests/test_wifi_deadlink.py on the real state machine: 32 passed with ZERO edits to that file. Area, 20 test files naming networkStuff.ino or the touched functions: 254 passed, 4 failed under pytest in tests/test_capture_discovery.py PasswordCase ('reading from stdin while output is captured', a pytest capture artefact; the file run by itself: Ran 34 OK; it names networkStuff.ino only in a docstring). Two differences from the old code, neither visible: the three witness reads now run at every unanswered probe instead of only at the eighth, and platformMaxFreeBlock() is also read when the check is not armed. Not wired to Ethernet yet (U1b).

2026-12-21 otgw-docs: second sighting, as relayed by the coordinator (tester report; otgw-docs has not seen a capture, no file path was given, so nothing below is read from data). 2.0.0-beta.697+74f83da, wired OTGW32, OT-Direct master with the two thermostat follow and push options on. About one hour after boot, telnet stops in the middle of an MQTT publish burst; heap about 80 kB free; no loop stalls reported; the firmware kept running (a state file was saved 12 minutes into the hang); no crash log.

Compared with the first report above (fw 642). SAME: wired unit, OT-Direct master, telnet ends mid MQTT publish burst, healthy heap (75-79 kB then, about 80 kB now), no reboot. NEW: (1) it still happens on 697, which is newer than 686: this is what AC1 asks, but AC1 needs a capture or a remote telemetry row, so it stays open until the tester's files are in; (2) about 1 h after boot, against 11 h 20 m and 14 h 40 m before, so it is not tied to long uptime; (3) a state file saved 12 minutes into the hang is the first sign that the firmware loop itself kept running during a hang (before, 'SAT kept running' was only the tester's word and not in the capture); this still does not show whether the OT engine and the network stack ran, so AC2 stays open; (4) the thermostat follow and push options were on: a configuration detail not recorded for the first sighting.

Asked of the tester through the coordinator, for AC1 and AC2: the capture of this hang, the state file with its timestamp, and if he can, a ping and ARP reply of the unit during the next hang plus the serial (USB CDC) log.

Tester follow-up, #beta-testing message 1584583225496567890, verbatim: "A clarification, during the hang the OT LED (bottom one) blinked slowly, which I was told means no OpenTherm connection(?) So the `sat_pid_state.json` save probably just means some timer still runs, not that OT-Direct was still working. Nothing gave a response, MQTT, ping, telnet. Ethernet module was still on though, green led solid, orange blinking."

This corrects point (3) of the note above: the state file save shows that some timer still ran, not that the loop or OT-Direct worked; the tester reads the slow OT LED blink as no OpenTherm connection. Open: whether the web page answered is not stated; the meaning of the slow blink is not read in code yet (otgw-dev-2 reads it); the cause is unknown. New compared with the first report, which had no LED or ping detail: the unit did not answer ping (tester's words, not measured by us). If that holds, the stack below the applications (lwIP, the W5500 driver or the chip) stopped answering, not only telnet, MQTT and HTTP; it is one of the AC2 witnesses (ping during the hang) but from a report, not a capture, so AC2 stays open. The W5500 link LEDs (green solid, orange blinking) say the PHY kept its link and saw traffic.

U1a pushed 2026-12-21: ac9702012 (beta.698) on origin/dev, push gate '1 commits checked, 0 findings'. Build build-20261221-134222.log: [SUCCESS] 174.99 s, flash 2318127 of 2424832 bytes (95.6 %, +48 bytes against beta.697); evaluate --quick 117 checks, 109 passed, 0 failed. Zip posted, message 1584553535335436358. The 4 PasswordCase failures of tests/test_capture_discovery.py under pytest are not caused by U1a: the same command gives '4 failed, 30 passed' with the same four names in a worktree at 0499982fd (the parent) and on this tree; the coordinator assigned the test fix to otgw-docs. Nothing ran on hardware yet: the canary on a WiFi unit (the probe arms, no dead verdict on a healthy LAN) is requested; U1b waits for its END report.

Second hang sighting (tester, fw 2.0.0-beta.697, 2026-12-21 about 1 h after boot; no ping, no MQTT, no telnet, Ethernet chip LEDs alive, slow LED blink, sat_pid_state.json written 12 min into the hang). Read at 74f83da2c, not run. The loop task was running: the 5-minute PID save is decided in satControlLoop() (SATcontrol.ino:9364-9368, called from loop at OTGW-firmware.ino:1409) and every slow LED blink on a wired unit comes from the loop (doTaskEvery1s :962-969 toggles LED2 and forces LED1 off whenever WiFi is not connected, which is always on the wire; feedWatchDog alive blink OTGW-Core.ino:1840-1843). The code's no-OT LED indicator only exists while WiFi is connected (:962-963, :1389-1391), so the blink is not an OpenTherm sign. lwIP's tcpip thread holding the core lock forever is ruled out: the loop takes that lock every second (sampleHeapWatermark :948, helperStuff.ino:745, platform_esp32.h:560). DNS all zeros cannot hang a lookup (esp-lwip dns.c:870-880 fails at once). Open, not separable by reading: the W5500 receive path or the tcpip thread blocked without the lock. No ping rules out an async_tcp-only cause (ICMP is answered on the tcpip thread). Proposal, not built: extend the U2 RTC record with an Ethernet receive counter and a tcpip-thread heartbeat counter.

Heartbeat record proposal (agreed by the coordinator as the next step, to go to Robert with the design proposal; not built). RTC slow memory is lost on a power cycle and the tester pulled the plug (reboot reason Power on), so the loop, which stayed alive in this hang, writes one 20-byte record to flash through the fsWriter queue when a counter has not advanced for 60 s while the link is up; RTC copy optional for soft resets (with U2: 48 of 100 free RTC bytes). Three counters, each kept as the uptime second of its last advance: tcpip thread heartbeat (tcpip_callback once a second), frames handed to lwIP (counting wrapper via esp_eth_update_input_path; safety of re-setting the path after the glue attached not yet read), W5500 driver task run time (ulTaskGetRunTimeCounter on w5500_tsk, esp-idf 9bb7aa84fe esp_eth_mac_w5500.c:983; the task wakes at least once a second in interrupt mode, :815-818; run-time stats on in sdkconfig). CONFIG_LWIP_STATS is off (sdkconfig:2695), so lwIP counters are not available. Does not cover a hang where the loop itself stops.
<!-- SECTION:NOTES:END -->
