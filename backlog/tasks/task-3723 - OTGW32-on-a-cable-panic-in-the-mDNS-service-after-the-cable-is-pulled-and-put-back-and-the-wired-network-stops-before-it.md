---
id: TASK-3723
title: >-
  OTGW32 on a cable: panic in the mDNS service after the cable is pulled and put
  back, and the wired network stops before it
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T06:14:57Z'
updated_date: '2026-12-23T07:23:11Z'
labels:
  - bug
  - network
  - crash
  - otgw32
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3686000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Field report on 2.0.0-beta.736 (OTGW32, cable only, no WiFi credentials): after about 7 hours all network traffic stopped while the unit kept running (telnet and MQTT in the same second, ports 23 and 80 dead). About 25 minutes later only the network cable was pulled and put back; the unit then restarted with a panic. The day before 2.0.0-beta.706 crashed on the same route. Both core dumps decode to the mDNS service task: _mdns_service_task, perform_event_action, _mdns_enable_pcb, _mdns_pcb_init, _udp_join_group, esp_netif_is_netif_up. The firmware always starts mDNS (startMDNS at boot, in switchToEthernet and after a hostname change) and no setting switches it off. Step 1 is a test build without mDNS for one tester, on its own lane, never pushed to dev. Robert allowed that test build on 2026-12-23 at 06:52. Related: TASK-3641, TASK-3649, TASK-3711.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A test build that differs from 2.0.0-beta.736 only by not starting mDNS, checked on the bench
- [ ] #2 The tester's result with and without mDNS is read back and quoted
- [ ] #3 The cause of the mDNS panic is shown by a test or a bench reproduction that fails on the old code
- [ ] #4 The fix passes the same reproduction
- [ ] #5 The loss of all network traffic before the panic is explained, or named as not explained with the evidence
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23: the first release candidate waits for this task (Robert, DM 1585194164726014025 and 1585194198347292713, answers to DM 1585193932424351805).
<!-- SECTION:NOTES:END -->
