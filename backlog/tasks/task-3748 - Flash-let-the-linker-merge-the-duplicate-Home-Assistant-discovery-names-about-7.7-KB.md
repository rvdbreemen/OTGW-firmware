---
id: TASK-3748
title: >-
  Flash: let the linker merge the duplicate Home Assistant discovery names,
  about 7.7 KB
status: To Do
assignee: []
created_date: '2026-12-23T12:56:41Z'
labels:
  - flash-size
  - homeassistant
milestone: 2.1.0
dependencies: []
ordinal: 3707000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The 860 ha_lbl and ha_name arrays become pointers to string literals, so 7666 B of duplicates merge. Topics, unique ids and names do not change. Related: lever 4 of TASK-2981. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A dump of all discovery messages before and after is byte-identical
- [ ] #2 App image size (.ino.bin) before and after on the same commit base is recorded
- [ ] #3 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->
