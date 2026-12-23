---
id: TASK-3769
title: >-
  Buffers that one board type never uses: telemetry work buffers, graph ring and
  BLE roster, up to 4.5 KB
status: To Do
assignee: []
created_date: '2026-12-23T15:27:46Z'
labels:
  - heap
  - telemetry
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3728000
workflow_history:
  - at: '2026-12-23T15:30:00Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Telemetry work buffers are static on the OTGW32, which never uses them, and can go to PSRAM on the Classic (1647 B). The static graph ring is dead on boards with PSRAM (2268 B). The BLE roster takes settings space on the OTGW32 (600 B). Graph ring: ADR-193 and ADR-053. Roster: a decision about roster entries in a settings file on a board without PSRAM. Source: memory audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local), findings diagnostics-1, diagnostics-3, diagnostics-11. Figures come from the symbols and from reading the code; nothing was built or measured. Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every use of a buffer that can be absent handles that; a test covers telemetry reset and the answer No without telemetry ever started
- [ ] #2 A settings file with roster entries survives a load and save on a board without PSRAM, or Robert has decided otherwise
- [ ] #3 ADR text that a part needs is accepted by Robert before that part is pushed
- [ ] #4 Bench on both boards: largest free block before and after, and the graph history still works
- [ ] #5 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->
