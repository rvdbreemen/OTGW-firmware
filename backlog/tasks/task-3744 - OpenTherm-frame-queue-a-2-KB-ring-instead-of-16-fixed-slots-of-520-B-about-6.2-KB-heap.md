---
id: TASK-3744
title: >-
  OpenTherm frame queue: a 2 KB ring instead of 16 fixed slots of 520 B, about
  6.2 KB heap
status: To Do
assignee: []
created_date: '2026-12-23T12:53:52Z'
updated_date: '2026-12-23T13:40:36Z'
labels:
  - heap
  - opentherm
milestone: 2.0.0
dependencies: []
ordinal: 3703000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
RAM 4. All boards. sizeof(OTFrameMsg) is 520, times 16 is 8320 B, while a frame line is mostly 9 characters. Report otFrameQueueDrops in the same change; nothing reads it today. ADR-129 decision 1 fixes the queue form. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An amendment of ADR-129 is accepted by Robert before the push
- [ ] #2 Host test: order, full ring, longest line and return of every item on all paths; tests/test_replay_timing.py green
- [ ] #3 Bench on a Classic with PIC and on an OTGW32: no dropped frames, free heap before and after
- [ ] #4 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3". This replaces "De rest na RC2" of 13:49 for memory.
<!-- SECTION:NOTES:END -->
