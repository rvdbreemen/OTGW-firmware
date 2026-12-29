---
id: TASK-3761
title: >-
  NimBLE pools, the BLE sensor table and unused pairing code out of internal
  RAM, about 8 KB on boards with PSRAM
status: To Do
assignee: []
created_date: '2026-12-23T15:07:37Z'
updated_date: '2026-12-29T19:44:34Z'
field_updated_at:
  content: '2026-12-29T19:44:34.031Z'
labels:
  - heap
  - ble
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3720000
workflow_history:
  - at: '2026-12-23T15:08:39Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Only boards with PSRAM run BLE. The NimBLE host pools (about 7.0 KB) still come from internal RAM although ADR-263 decided PSRAM; the live sensor table is 444 B; the security manager (about 660 B) is compiled in although the firmware only scans. The pairing part needs an amendment of ADR-185. After TASK-3691, which touches the same files. Source: memory audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local), findings libs-config-6, tasks-stacks-6, gap-2, gap-5. Figures come from the symbols and from reading the code; nothing was built or measured. Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 scripts/check_nimble_overrides.py also checks that the pools use external memory, and goes red on the present configuration
- [ ] #2 BLE does not start when the sensor table cannot be allocated
- [ ] #3 The amendment of ADR-185 for the pairing part is accepted by Robert before that part is pushed
- [ ] #4 Bench Classic with PSRAM: internal and external free heap before and after BLE start, and scans go on during settings writes and an OTA
- [ ] #5 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
