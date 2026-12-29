---
id: TASK-3757
title: >-
  Boards with PSRAM: stack of the webhook and weather task in PSRAM, 8 KB
  internal heap
status: To Do
assignee: []
created_date: '2026-12-23T13:02:58Z'
updated_date: '2026-12-29T19:44:30Z'
field_updated_at:
  content: '2026-12-29T19:44:30.086Z'
labels:
  - heap
  - firmware
milestone: 2.1.0
dependencies: []
ordinal: 3716000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Classic with PSRAM only. Option A of TASK-3690, not built. ADR-263 limits PSRAM buffers to BLE and remote telemetry. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The ADR-263 amendment is accepted by Robert before the push
- [ ] #2 Shown that this task never writes flash or runs with the flash cache off
- [ ] #3 Bench Classic: webhook and weather fetch while another task writes flash
- [ ] #4 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3". This replaces "De rest na RC2" of 13:49 for memory.

Smaller first step: a stack of 6144 B in internal memory, after a measurement with the longest POST. The PSRAM variant needs a change of ADR-263.

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
