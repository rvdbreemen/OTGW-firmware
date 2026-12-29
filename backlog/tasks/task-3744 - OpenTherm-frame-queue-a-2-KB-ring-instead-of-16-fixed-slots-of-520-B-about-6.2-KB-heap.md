---
id: TASK-3744
title: >-
  OpenTherm frame queue: a 2 KB ring instead of 16 fixed slots of 520 B, about
  6.2 KB heap
status: To Do
assignee: []
created_date: '2026-12-23T12:53:52Z'
updated_date: '2026-12-29T19:44:20Z'
field_updated_at:
  content: '2026-12-29T19:44:20.601Z'
labels:
  - heap
  - opentherm
milestone: 2.1.0
dependencies: []
ordinal: 3703000
workflow_history:
  - at: '2026-12-24T08:22:07Z'
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
RAM 4. All boards. sizeof(OTFrameMsg) is 520, times 16 is 8320 B, while a frame line is mostly 9 characters. Report otFrameQueueDrops in the same change; nothing reads it today. ADR-129 decision 1 fixes the queue form. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 ADR-391 is accepted by Robert before the push
- [ ] #2 Host test: order, full ring, longest line and return of every item on all paths; tests/test_replay_timing.py green; also two longest lines from a start position near byte 1,000 (one before the end of the ring, one after it), and a line that ends exactly at the end
- [ ] #3 Bench on a Classic with PIC and on an OTGW32: no dropped frames, free heap before and after
- [ ] #4 python evaluate.py --quick shows no new FAIL and the affected host tests pass
- [ ] #5 Lost lines are shown as hd_otframe_drops in the device information.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3". This replaces "De rest na RC2" of 13:49 for memory.

2026-12-24: ADR-391 is Accepted (d2acae63f). Robert, typed in the coordinator session, read 02:37 on 2026-12-24: "Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee." The coordinator read the full text; Robert did not.

Old text of AC1: An amendment of ADR-129 is accepted by Robert before the push

Old text of AC2: Host test: order, full ring, longest line and return of every item on all paths; tests/test_replay_timing.py green

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
