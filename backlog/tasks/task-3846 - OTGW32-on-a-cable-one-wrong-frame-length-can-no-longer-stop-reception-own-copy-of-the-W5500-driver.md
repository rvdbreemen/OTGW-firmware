---
id: TASK-3846
title: >-
  OTGW32 on a cable: one wrong frame length can no longer stop reception (own
  copy of the W5500 driver)
status: In Progress
assignee:
  - '@otgw-dev'
created_date: '2026-12-25T06:42:37Z'
updated_date: '2026-12-25T07:23:20Z'
field_updated_at:
  assignee: '2026-12-25T06:45:13.213Z'
  content: '2026-12-25T07:23:20.945Z'
  status: '2026-12-25T07:23:20.944Z'
labels:
  - network
  - otgw32
milestone: 2.0.0
dependencies: []
references:
  - ADR-402
priority: high
ordinal: 3802000
workflow_history:
  - at: '2026-12-25T06:42:39Z'
    status: To Do
  - at: '2026-12-25T07:23:20Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The W5500 is the chip for the network cable on the OTGW32. Its driver in our core has a known fault: after one frame with an impossible length it can keep reading and receive nothing any more. ESP-IDF v5.5.6 repairs that, but our core has an older version, and a loop after a chip reset remains (issue 200 of espressif/esp-eth-drivers). ADR-402: the firmware gets its own copy of the driver file of v5.5.6 with one extra line. Shown on a simulated chip only. It is not known whether this fault causes a hang in the field.

Robert, interactive, 2026-12-25, about 07:34: "In 2.0.0 vóór RC3 (Recommended)". To a network cable for an OTGW32 on the test bench: "Nee".

There is no cable on the test bench, so criterion 8 stays open and the task ends In Review.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Red then green on the simulated chip (tests/test_w5500_rx_loop.py): the driver of our core loops or stands still after a wrong length, the copy goes on in all 28 cases and also after a chip reset between two frames
- [ ] #2 The copy and w5500.h stand once in the repository, in src/OTGW-firmware/, and are equal to v5.5.6 outside the marked lines; the test compares them. Both keep their Apache-2.0 header
- [ ] #3 The linker map of the build shows that esp_eth_mac_w5500 comes from our file and not from libesp_eth.a. Shown with scripts/check_w5500_override.py, which fails on beta.883
- [ ] #4 The build stops with a clear text when the core brings another version of ESP-IDF. Shown red once. The test compiles the copy against another version and expects the stop
- [ ] #5 Image size and static RAM are measured against the build before it, and both stay under their limits
- [ ] #6 An OTGW32 without a cable starts, and WiFi, the web page and MQTT work as before (test bench, .76)
- [ ] #7 Release notes and manual do not say that this repairs a hang that users reported
- [ ] #8 Field proof: a named public beta carries the code, and an OTGW32 that uses a cable reports through telemetry or a tester that all of this works over the cable: the web page and MQTT for a day, one firmware update, one large download from the gateway, the cable out for 10 seconds and back, the cable out for 1 minute and back
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
A good field report shows that the new driver works on a real chip. It does not show that the old fault ever happened to anybody. The large download is in criterion 8 because the newer driver file also changes a check before sending; during an update the gateway mostly receives (otgw-dev, 2026-12-25).
<!-- SECTION:NOTES:END -->
