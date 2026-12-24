---
id: TASK-3814
title: >-
  flash scripts refuse an OTGW32 on the network cable: device/info gives the
  Ethernet MAC, the USB check expects the chip MAC
status: To Do
assignee: []
created_date: '2026-12-24T08:35:29Z'
updated_date: '2026-12-24T08:35:33Z'
field_updated_at:
  content: '2026-12-24T08:35:33.857Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
`--update --host` and menu choice 1 compare `macaddress` of /api/v2/device/info with the MAC address esptool reads over USB (TASK-3258). On an OTGW32 that uses the network cable the firmware gives the derived Ethernet address, so the two differ and the script stops with "that is a different board. Nothing was written.". Nothing is damaged, but the choice that keeps the settings cannot be used on the cable.

Source, from reading the code only, not tried on a unit: src/OTGW-firmware/Ethernet.ino:43-49 (deriveEthMAC), the macaddress field in src/OTGW-firmware/restAPI.ino (line 3959 at c9b74907d), verify_usb_unit_is_host in flash_otgw.sh and :verify_usb_host in flash_otgw.bat. Found by the second reader of TASK-3789.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 On an OTGW32 on the cable the check recognises its own board; a different board is still refused. Test red on the old scripts, green on the new ones.
- [ ] #2 Both scripts behave the same.
- [ ] #3 Bench: an OTGW32 on the cable, menu choice 1, the settings are equal per key afterwards.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, recorded 09:34 on 2026-12-24: "Later, in 2.0.1". It goes into the known issues of 2.0.0. The priority is the choice of the coordinator.
<!-- SECTION:NOTES:END -->
