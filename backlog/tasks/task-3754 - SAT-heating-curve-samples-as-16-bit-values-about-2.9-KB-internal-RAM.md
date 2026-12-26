---
id: TASK-3754
title: SAT heating-curve samples as 16 bit values, about 2.9 KB internal RAM
status: In Progress
assignee: []
created_date: '2026-12-23T13:00:51Z'
updated_date: '2026-12-26T15:27:58Z'
field_updated_at:
  content: '2026-12-26T15:27:58.531Z'
  status: '2026-12-26T15:27:58.531Z'
labels:
  - heap
  - sat
milestone: 2.0.0
dependencies: []
ordinal: 3713000
workflow_history:
  - at: '2026-12-26T15:27:58Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
_hcr_samples holds 1440 floats, 5760 B; TASK-3687 removed only its sorted copy. With int16 the advice text can differ when a median lies within 0.0005 K of the 0.5 K limit. Also found: one sample per control tick (default 30 s), so the ring holds 12 h, while the comment says a day. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test old against new on random samples
- [ ] #2 check_static_ram.py before and after on the same commit base is recorded and the baseline is lowered in the same change
- [ ] #3 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
The first criterion (ask Sergeant D) and the label are removed. Robert, typed 2026-12-23 14:09: "Ik wil niet dat je voor geheugen verbeteringen SergeantD gaat vragen, dat moet gewoon door."

Storage only: int16, clamped, 1440 slots as today. Separate finding, not part of this task: one sample per control tick (SATcontrol.ino:9153, default 30 s, SATtypes.h:565) fills the ring in 12 hours, while boards.h:136 says one day, SATcycles.ino:1633 says every 15 minutes and firmware-sat-spec.md:1411 asks for the samples of a day. The SAT session handles that after this task has landed.

Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3". This replaces "De rest na RC2" of 13:49 for memory.

2026-12-26: the ring holds thousandths of a degree in 16 bits. One function, _hcrToMilli(), converts for both writers (satHCRAddSample() and the load of the file): it rounds to the nearest value and limits to +/- 32.767. A sample that is not a number becomes 0; before, it went into the sort as a float. The control loop adds a sample only with a valid room temperature.

The change is exact, not only close: satPidError() rounds the error to thousandths. The host test finds no difference for all 65,535 values that fit and for every target of 5.0..30.0 against every room temperature of -10.00..50.00, and the median equals that of the float ring bit for bit. The file keeps two decimals, 1440 slots and one sample per tick stay as they were.

Robert, typed in the coordinator session, 2026-12-26 15:18: "Pak 3868,3869,3741 en 3742 plus 3767, 3754 en 3769. 1. Ja, de echte fouten moeten er opgelost worden, dus pak ze. En het geheugen ook. Zorg dan dat ze in RC3 meekomen." So this task goes into RC3.
<!-- SECTION:NOTES:END -->
