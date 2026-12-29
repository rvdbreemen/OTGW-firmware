---
id: TASK-3814
title: >-
  flash scripts refuse an OTGW32 on the network cable: device/info gives the
  Ethernet MAC, the USB check expects the chip MAC
status: In Progress
assignee: []
created_date: '2026-12-24T08:35:29Z'
updated_date: '2026-12-29T22:17:51Z'
field_updated_at:
  status: '2026-12-29T20:04:51.074Z'
  content: '2026-12-29T22:17:51.986Z'
labels:
  - tooling
  - flash-script
milestone: 2.0.1
dependencies: []
priority: medium
ordinal: 3770000
workflow_history:
  - at: '2026-12-24T08:35:31Z'
    status: To Do
  - at: '2026-12-29T20:04:51Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 2]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
`--update --host` and menu choice 1 compare `macaddress` of /api/v2/device/info with the MAC address esptool reads over USB (TASK-3258). On an OTGW32 that uses the network cable the firmware gives the derived Ethernet address, so the two differ and the script stops with "that is a different board. Nothing was written.". Nothing is damaged, but the choice that keeps the settings cannot be used on the cable.

Source, from reading the code only, not tried on a unit: src/OTGW-firmware/Ethernet.ino:43-49 (deriveEthMAC), the macaddress field in src/OTGW-firmware/restAPI.ino (line 3959 at c9b74907d), verify_usb_unit_is_host in flash_otgw.sh and :verify_usb_host in flash_otgw.bat. Found by the second reader of TASK-3789.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 On an OTGW32 on the cable the check recognises its own board; a different board is still refused. Test red on the old scripts, green on the new ones.
- [x] #2 Both scripts behave the same.
- [ ] #3 Bench: an OTGW32 on the cable, menu choice 1, the settings are equal per key afterwards.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, recorded 09:34 on 2026-12-24: "Later, in 2.0.1". It goes into the known issues of 2.0.0. The priority is the choice of the coordinator.

2026-12-29 otgw-docs: fix merged to dev 728926f9b (fix(flash): accept the derived Ethernet MAC on a cabled OTGW32, TASK-3814; no bump). flash_otgw.sh and flash_otgw.bat accept the derived Ethernet MAC (chip MAC with the locally-administered bit 0x02) next to the chip MAC of device/info; a different board is still refused. Tests: tests/test_flash_usb_host_mac_3258.py 15/15 OK on the merged dev (run 2026-12-29 by otgw-docs, 229 s), with new cases in both the sh and the bat harness (red on the old scripts per dev-4). AC1 and AC2 ticked (both scripts changed and both harnesses have the new case). AC3 LEFT OPEN: bench on an OTGW32 on the cable, menu choice 1, settings equal per key afterwards not done (our bench units have no W5500: .63 and .76 ethernetpresent false); needs a cabled OTGW32 (bench or field).

2026-12-29 coordinator: AC3 (bench on a cabled OTGW32: menu choice 1, settings equal per key) stays open; our bench units lack a W5500, so it needs field proof or a Robert waiver later. Task stays open / In Progress.

2026-12-29 otgw-docs: no bench evidence this round (bench units have no W5500); AC3 remains open pending a cabled OTGW32 with W5500 or a waiver from Robert. No tick.
<!-- SECTION:NOTES:END -->
