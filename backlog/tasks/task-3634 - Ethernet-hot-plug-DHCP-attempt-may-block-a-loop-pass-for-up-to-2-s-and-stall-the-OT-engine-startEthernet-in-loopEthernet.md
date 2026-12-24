---
id: TASK-3634
title: >-
  Ethernet hot-plug DHCP attempt may block a loop pass for up to 2 s and stall
  the OT engine (startEthernet in loopEthernet)
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-21T10:17:33Z'
updated_date: '2026-12-24T12:56:56Z'
field_updated_at:
  status: '2026-12-24T12:56:56.136Z'
  content: '2026-12-24T12:56:56.136Z'
labels:
  - bug
  - ethernet
  - network
  - needs-verification
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 3626000
workflow_history:
  - at: '2026-12-24T12:56:56Z'
    from: To Do
    status: In Review
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by reading code, NOT verified on hardware (architect, 2026-12-21, origin/dev 20b97d4a8). loopEthernet() runs on a 5 s timer (Ethernet.ino:176-178); with a link up while the unit is on WiFi it calls startEthernet(2000) (Ethernet.ino:193), which calls Ethernet.begin(ethMac, dhcpTimeoutMs) (Ethernet.ino:77). If begin() blocks for its timeout, a cable with a link but no DHCP answer blocks a loop pass for up to 2 s every 5 s. The OT-Direct engine runs from loop() (runOTDirectEngine, OTGW-firmware.ino:1220), and the OpenTherm specification v4.2 asks for a master frame at least every 1 s plus 15 percent. initEthernet() has the same call with 1000 ms in setup() (Ethernet.ino:154). ADR-363 (Accepted) says the DHCP wait is non-blocking; this task covers the hot-plug path that exists today. Related: TASK-3339 (wired-first wiring, may fix it in the same code), TASK-3629 (other Ethernet bug, DNS).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The library is read and the task notes state, with file and line, whether Ethernet.begin(mac, timeout) blocks for the timeout and whether DHCP continues after it returns
- [x] #2 Reproduction or host test on the real loopEthernet code: link up without a DHCP answer; the longest loop pass is measured or bounded and shown above 1150 ms on the old code (red), or the task is closed as not a defect with that evidence
- [x] #3 With the fix no loop pass waits on DHCP: the same test shows the longest pass below 1150 ms (green) and the cable is still taken when DHCP answers
- [ ] #4 Field or bench evidence on an OTGW32 with a cable, or a waiver in Robert's own words
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Source facts (otgw-dev-2, 2026-12-21, read in EthernetESP32 1.0.2 as fetched by pioarduino for esp32-combo): Ethernet.cpp:50-63 begin(mac, timeout) calls beginETH() and then waits in while(!hasIP()) delay(10) only while timeout > 0 and not expired; begin(mac, 0) returns at once. So startEthernet(2000) in loopEthernet() can hold one loop pass up to 2 s when the link is up and DHCP is slow (the OT engine runs from loop(): runOTDirectEngine, OTGW-firmware.ino:1220, :1276, :1302). That DHCP keeps running in esp_netif after begin(mac, 0) returns is an inference (lwIP dhcpc runs on the tcpip task, not in that loop), not yet shown on hardware. Owned with TASK-3339 U5 (coordinator 2026-12-21): the fix is begin(mac, 0) plus a deadline polled every loop pass, the same mechanism U3c needs for the 10 s boot wait (ADR-363, non-blocking).

AC1 reading, opened by me 2026-12-21 (EthernetESP32 1.0.2, .pio/libdeps/esp32-combo/EthernetESP32/src/Ethernet.cpp:50-63): begin(mac, timeout) calls beginETH(mac) and then, only inside 'if (timeout)', loops 'while (!hasIP() && ((millis() - start) < timeout)) { delay(10); }'. So startEthernet(2000) in loopEthernet() can block the loop task for up to the timeout, and begin(mac, 0) returns right after beginETH(). end() (:104 onward) waits 'while (getStatusBits() & ESP_NETIF_STARTED_BIT) { delay(10); }' at :113-115 with no time limit. NOT read: what beginETH() itself can wait on, and whether DHCP keeps running after begin() returns with timeout 0 (to be read for TASK-3339 U3c).

TASK-3641 part A (2026-12-21) removes the wait this task is about. AC1: begin(mac, timeout) waits up to the timeout in a delay(10) loop (EthernetESP32 Ethernet.cpp:56-60) and the DHCP client keeps running after it returns (it is started by the driver at link-up, esp_netif_handlers.c:48-49). AC2: tests/test_eth_dhcp_once_3641.py test_no_loop_pass_waits_on_dhcp on the old code: the longest pass inside loopEthernet() is 1700 ms and 2000 ms (above 1150). AC3: on the fix 0 ms in four scenarios and the cable is still taken. AC4 (bench or field on a cabled OTGW32) stays open. The host test models the library; it does not prove the chip.

2026-12-24 otgw-docs: state set to In Review. The code (0ca8236e1, TASK-3641) is in the public betas and AC1 to AC3 are met; AC4 waits for an OTGW32 with a cable or for the words of Robert.
<!-- SECTION:NOTES:END -->
