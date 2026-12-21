---
id: TASK-3628
title: >-
  OTGW32 on Ethernet loses all network I/O at once (telnet, MQTT, HTTP, WS) with
  a healthy heap and does not recover
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-21T09:40:02Z'
updated_date: '2026-12-21T09:49:14Z'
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
