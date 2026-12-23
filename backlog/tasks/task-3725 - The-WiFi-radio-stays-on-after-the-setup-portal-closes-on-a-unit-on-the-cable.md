---
id: TASK-3725
title: The WiFi radio stays on after the setup portal closes on a unit on the cable
status: To Do
assignee: []
created_date: '2026-12-23T07:20:30Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3688000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
switchToEthernet() switches WiFi off first; the next loopWifi() pass calls stopConfigPortal(), and WiFiManager then starts the access point again, waits 1000 ms and sets station mode (read, not run). A unit without stored WiFi takes this route at every start with a cable and then runs on the cable with the radio on. Source: OTGW-field-data/_comms/task-3723-no-mdns/switch-plan-v2.md unit B. It lands together with TASK-3711, which is in the same function. Robert approved the task and its gate on the first release candidate (DM 1585194164726014025 and 1585194198347292713, answers to DM 1585193932424351805).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real switchToEthernet() and loopWifiPortal() with a portal stub that behaves as the library: red on the old code (WiFi is not off at the end), green on the fix (off, and no wait)
- [ ] #2 Bench without a cable (bench-only image): after the switch the WiFi mode is off and the length of the longest loop pass is measured
- [ ] #3 A tester sees no WiFi network of the gateway while the unit runs on the cable
<!-- AC:END -->
