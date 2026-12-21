---
id: TASK-3634
title: >-
  Ethernet hot-plug DHCP attempt may block a loop pass for up to 2 s and stall
  the OT engine (startEthernet in loopEthernet)
status: To Do
assignee: []
created_date: '2026-12-21T10:17:33Z'
labels:
  - bug
  - ethernet
  - network
  - needs-verification
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 3626000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by reading code, NOT verified on hardware (architect, 2026-12-21, origin/dev 20b97d4a8). loopEthernet() runs on a 5 s timer (Ethernet.ino:176-178); with a link up while the unit is on WiFi it calls startEthernet(2000) (Ethernet.ino:193), which calls Ethernet.begin(ethMac, dhcpTimeoutMs) (Ethernet.ino:77). If begin() blocks for its timeout, a cable with a link but no DHCP answer blocks a loop pass for up to 2 s every 5 s. The OT-Direct engine runs from loop() (runOTDirectEngine, OTGW-firmware.ino:1220), and the OpenTherm specification v4.2 asks for a master frame at least every 1 s plus 15 percent. initEthernet() has the same call with 1000 ms in setup() (Ethernet.ino:154). ADR-363 (Accepted) says the DHCP wait is non-blocking; this task covers the hot-plug path that exists today. Related: TASK-3339 (wired-first wiring, may fix it in the same code), TASK-3629 (other Ethernet bug, DNS).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The library is read and the task notes state, with file and line, whether Ethernet.begin(mac, timeout) blocks for the timeout and whether DHCP continues after it returns
- [ ] #2 Reproduction or host test on the real loopEthernet code: link up without a DHCP answer; the longest loop pass is measured or bounded and shown above 1150 ms on the old code (red), or the task is closed as not a defect with that evidence
- [ ] #3 With the fix no loop pass waits on DHCP: the same test shows the longest pass below 1150 ms (green) and the cable is still taken when DHCP answers
- [ ] #4 Field or bench evidence on an OTGW32 with a cable, or a waiver in Robert's own words
<!-- AC:END -->
