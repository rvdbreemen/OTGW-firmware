---
id: TASK-3628
title: >-
  OTGW32 on Ethernet loses all network I/O at once (telnet, MQTT, HTTP, WS) with
  a healthy heap and does not recover
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-21T09:40:02Z'
updated_date: '2026-12-21T12:39:36Z'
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
<!-- SECTION:NOTES:END -->
