---
id: TASK-3758
title: >-
  PIC transmit queue: a byte ring instead of 32 slots of 134 B, about 2.7 KB
  heap
status: To Do
assignee: []
created_date: '2026-12-23T13:03:39Z'
updated_date: '2026-12-29T19:44:31Z'
field_updated_at:
  content: '2026-12-29T19:44:31.287Z'
labels:
  - heap
  - pic
milestone: 2.1.0
dependencies: []
ordinal: 3717000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
OTGW Classic only. After TASK-3688, which removes this queue on OT-Direct boards, and after the frame queue ring. The largest real burst is not known. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The largest burst on port 25238 is measured first and fits the ring
- [ ] #2 Order and pacing towards the PIC stay as ADR-130 and ADR-138 require; their amendment is accepted by Robert before the push
- [ ] #3 Bench Classic: OTmonitor and the web UI work as before, no dropped commands
- [ ] #4 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3". This replaces "De rest na RC2" of 13:49 for memory.

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
