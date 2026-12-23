---
id: TASK-3754
title: SAT heating-curve samples as 16 bit values, about 2.9 KB internal RAM
status: To Do
assignee: []
created_date: '2026-12-23T13:00:51Z'
labels:
  - heap
  - sat
  - needs-sergeant-d
milestone: 2.1.0
dependencies: []
ordinal: 3713000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
_hcr_samples holds 1440 floats, 5760 B; TASK-3687 removed only its sorted copy. With int16 the advice text can differ when a median lies within 0.0005 K of the 0.5 K limit. Also found: one sample per control tick (default 30 s), so the ring holds 12 h, while the comment says a day. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Sergeant D has agreed with the rounding and answered whether the ring must hold 12 or 24 hours, recorded in the register first
- [ ] #2 Host test old against new on random samples
- [ ] #3 check_static_ram.py before and after on the same commit base is recorded and the baseline is lowered in the same change
- [ ] #4 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->
