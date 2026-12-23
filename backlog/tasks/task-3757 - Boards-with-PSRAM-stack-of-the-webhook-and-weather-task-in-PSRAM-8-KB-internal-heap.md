---
id: TASK-3757
title: >-
  Boards with PSRAM: stack of the webhook and weather task in PSRAM, 8 KB
  internal heap
status: To Do
assignee: []
created_date: '2026-12-23T13:02:58Z'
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
