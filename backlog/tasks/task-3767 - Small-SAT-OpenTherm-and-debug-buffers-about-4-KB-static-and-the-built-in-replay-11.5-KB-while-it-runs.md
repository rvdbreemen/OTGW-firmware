---
id: TASK-3767
title: >-
  Small SAT, OpenTherm and debug buffers, about 4 KB static, and the built-in
  replay 11.5 KB while it runs
status: To Do
assignee: []
created_date: '2026-12-23T15:15:24Z'
updated_date: '2026-12-26T08:55:44Z'
field_updated_at:
  content: '2026-12-26T08:55:44.622Z'
labels:
  - heap
  - debug
milestone: 2.0.1
dependencies: []
priority: medium
ordinal: 3726000
workflow_history:
  - at: '2026-12-23T15:18:27Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Fourteen small items: working buffers of the other board type (1088 B), settings parse buffers (521 B), the replay line (512 B), a second log copy (512 B), telnet receive buffers (500 B), the simulation command trace (sat-12 and diagnostics-10 are the same ring, 224 or 336 B), pressure ring (242 B), message buffers (232 B), forecast (192 B), two per-message tables (134 B), Dallas records (128 B) and the unread off-time sum of the hourly buckets (96 B; the cycle history of sat-7 went with TASK-3741). SAT control does not change. ADR-053 and ADR-247 apply. Each part is its own commit. Source: memory audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local), findings sat-7 (rest), sat-10, sat-11, sat-12, ot-pic-4, ot-pic-6, ot-pic-7, diagnostics-7, diagnostics-8, diagnostics-10, gap-3, gap-7, gap-8, gap-9. Figures come from the symbols and from reading the code; nothing was built or measured. Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every part has a host test that gives the same result before and after
- [ ] #2 Robert has decided about the shorter simulation command trace, which changes an array in the SAT status answer, before that part starts
- [ ] #3 ADR text that a part needs is accepted by Robert before that part is pushed
- [ ] #4 The built-in replay gives the same bytes as tests/fixtures/otgw_simulation.builtin.log
- [ ] #5 scripts/check_static_ram.py before and after shows the saving, and the baseline is lowered in the same change
- [ ] #6 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.
<!-- SECTION:NOTES:END -->
