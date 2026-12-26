---
id: TASK-3755
title: >-
  Test builds: diagnostic buffers only when they are used, about 4.8 KB internal
  RAM
status: To Do
assignee: []
created_date: '2026-12-23T13:01:28Z'
updated_date: '2026-12-26T08:55:03Z'
field_updated_at:
  content: '2026-12-26T08:55:03.454Z'
labels:
  - heap
  - diagnostics
milestone: 2.0.1
dependencies: []
ordinal: 3714000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Prerelease builds only, no gain in a stable release: g_restRows 2828 B on demand, the heap-hold table 1020 B as a list inside the held blocks, g_tcpRing samples 956 B smaller. Separate point, all builds: the connect trace tables sConnProbe and sConnTrace, 992 B, are a bench criterion of ADR-265, so removing them needs an amendment. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Null checks at all four users of g_restRows, with a test
- [ ] #2 The diagnostics give the same output as before when switched on
- [ ] #3 check_static_ram.py before and after on the same commit base is recorded and the baseline is lowered in the same change
- [ ] #4 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3". This replaces "De rest na RC2" of 13:49 for memory.

Keep the 512 B rring until TASK-3692 AC3 is closed; g_tcpRing (480 B) can go without loss.

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.
<!-- SECTION:NOTES:END -->
