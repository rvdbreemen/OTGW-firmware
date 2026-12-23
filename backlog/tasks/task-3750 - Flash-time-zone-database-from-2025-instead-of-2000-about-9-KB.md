---
id: TASK-3750
title: 'Flash: time zone database from 2025 instead of 2000, about 9 KB'
status: To Do
assignee: []
created_date: '2026-12-23T12:58:10Z'
labels:
  - flash-size
  - firmware
milestone: 2.1.0
dependencies: []
ordinal: 3709000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
AceTime zone data takes about 37 KB, version 2022g, from the year 2000. All zone names stay. The generator must write the AceTime 2.0.1 format, or the library is updated as well. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 All 596 zone names still exist, and their UTC offsets for 2026 and 2027 match a current tz database; differences are listed
- [ ] #2 App image size (.ino.bin) before and after on the same commit base is recorded
- [ ] #3 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->
