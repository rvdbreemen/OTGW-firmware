---
id: TASK-3748
title: >-
  Flash: let the linker merge the duplicate Home Assistant discovery names,
  about 7.7 KB
status: To Do
assignee: []
created_date: '2026-12-23T12:56:41Z'
updated_date: '2026-12-29T19:44:23Z'
field_updated_at:
  content: '2026-12-29T19:44:23.929Z'
labels:
  - flash-size
  - homeassistant
milestone: 2.1.0
dependencies:
  - TASK-3797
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24: milestone from 2.1.0 to 2.0.0, after RC2. Robert, interactive in the coordinator session, read back 02:05: "Ja, na RC2 in 2.0.0 (Recommended)".

2026-12-24 otgw-architect: goes in one lane with TASK-3803. This task is the first commit; the same dump proves both.

Milestone from 2.0.0 to 2.0.1. Robert, interactive in the coordinator session, read back 19:20 on 2026-12-24, on the question about the savings that are not built yet: "Alleen de flashtaken". No lane or commit with code for this task was found on that day.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
