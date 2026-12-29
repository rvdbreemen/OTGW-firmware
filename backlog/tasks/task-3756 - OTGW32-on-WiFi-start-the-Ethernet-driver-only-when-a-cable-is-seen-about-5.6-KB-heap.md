---
id: TASK-3756
title: >-
  OTGW32 on WiFi: start the Ethernet driver only when a cable is seen, about 5.6
  KB heap
status: To Do
assignee: []
created_date: '2026-12-23T13:02:11Z'
updated_date: '2026-12-29T19:44:28Z'
field_updated_at:
  content: '2026-12-29T19:44:28.923Z'
labels:
  - heap
  - otgw32
  - network
milestone: 2.1.0
dependencies: []
ordinal: 3715000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The W5500 driver starts on every OTGW32 and never stops. No gain on a wired unit. The path without a driver is a design, not yet shown to work. Only after TASK-3628, TASK-3641 and TASK-3649 are settled; check against ADR-364. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A cable plugged in later is found without a restart, and a failed late start stays on WiFi and is tried again
- [ ] #2 The Ethernet settings stay visible without a cable
- [ ] #3 Bench OTGW32: free heap before and after, and cable in and out 10 times
- [ ] #4 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3". This replaces "De rest na RC2" of 13:49 for memory.

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
