---
id: TASK-3753
title: >-
  Measure first: stack low points of async_tcp and esp_timer, at most 8.7 KB
  heap, not proven
status: To Do
assignee: []
created_date: '2026-12-23T13:00:10Z'
updated_date: '2026-12-29T19:44:27Z'
field_updated_at:
  content: '2026-12-29T19:44:27.430Z'
labels:
  - heap
  - research
milestone: 2.1.0
dependencies: []
ordinal: 3712000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
async_tcp 16384 B, perhaps 12288 (4096 B was too small, TASK-989); esp_timer 8704 B, IDF default 4096 B. There is no measurement of the real use of either. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Low point of both stacks measured on both board types under web load with low heap, WiFi reconnects, BLE and OTA
- [ ] #2 A written advice per stack with the margin; a change gets its own task and ADR
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3". This replaces "De rest na RC2" of 13:49 for memory.

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
