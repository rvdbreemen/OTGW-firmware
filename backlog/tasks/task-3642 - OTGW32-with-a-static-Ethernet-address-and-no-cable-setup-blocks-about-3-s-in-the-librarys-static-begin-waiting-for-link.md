---
id: TASK-3642
title: >-
  OTGW32 with a static Ethernet address and no cable: setup() blocks about 3 s
  in the library's static begin() waiting for link
status: To Do
assignee: []
created_date: '2026-12-21T13:56:00Z'
updated_date: '2026-12-22T12:09:01Z'
labels:
  - bug
  - firmware
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 3633000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Finding by otgw-architect while reading for TASK-3641, existing code; lines opened by otgw-docs on origin/dev. Call chain: setup() (OTGW-firmware.ino:452) calls initEthernet() on a confirmed OTGW32 (OTGW-firmware.ino:694); initEthernet() (Ethernet.ino:175) calls startEthernet(1000) (Ethernet.ino:181); with settings.eth.bStaticIP set, startEthernet() calls the static Ethernet.begin(ethMac, ip, dns, gw, sn) (Ethernet.ino:72), which returns nothing and ignores the 1000 ms argument. In EthernetESP32 1.0.2, src/Ethernet.cpp:86-89, that begin() ends with 'while (!linkUp() && ((millis() - start) < 3000)) delay(10);'. So with a static address and no cable the boot waits the full 3000 ms inside setup() before the next step; with a cable the wait ends at link up. The DHCP path is bounded by our own timeout (Ethernet.ino:77) and the hot-plug retry at Ethernet.ino:221 only runs when the link is already up, so it does not hit this wait (TASK-3634 covers its DHCP stall). TASK-3641 plan A changes the DHCP path only and leaves this static path as it is. Effect today: about 3 s added to every boot of an OTGW32 configured for a static address without a cable; no data loss, nothing else known. Not measured yet: the 3 s are read from the library code, not timed on a unit.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The block is shown with file:line (Ethernet.ino:72 into EthernetESP32 Ethernet.cpp:86-89) and a host or bench timing of setup() with a static address and no cable
- [ ] #2 The wait is removed or bounded so setup() does not block on a missing cable (for example a non-blocking static config, with the link checked later in the loop)
- [ ] #3 A test is red on the old code and green on the fix
- [ ] #4 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
