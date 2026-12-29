---
id: TASK-3805
title: 'Flash: smaller OpenTherm tables and log helpers, about 10.8 KB'
status: To Do
assignee: []
created_date: '2026-12-24T01:23:21Z'
updated_date: '2026-12-29T19:44:57Z'
field_updated_at:
  content: '2026-12-29T19:44:57.620Z'
labels:
  - flash-size
  - opentherm
  - rest-api
milestone: 2.1.0
dependencies:
  - TASK-3797
  - TASK-3742
references:
  - OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md
priority: medium
ordinal: 3761000
workflow_history:
  - at: '2026-12-24T01:23:22Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Items A9, A13, A14, A15 and A17. Five commits. (a) getOTGWValue() (OTGW-Core.ino:7223) as a table instead of 116 cases; one id has another field name (OT_SolarStorageMaster). (b) Pack OTmap from 28 to 12 B per row and change all readers together. (c) AddLog and AddLogf call a function instead of being copied at every line. (d) The REST snapshots copy the state instead of making a default one first. (e) s_dlBuf (sensors_ext.ino:48) without initial value, so 2 KB of zeros leave the image. TASK-3742 part (b) edits the same lines and comes first. Source: OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md. The sizes are calculated from the 777 image, nothing was built. Not before RC2 is out. Robert, interactive in the coordinator session, read back in the transcript (2026-12-24 02:05, 2026-12-24T01:05:36Z): "Ja, na RC2 in 2.0.0 (Recommended)" on the group of 20 safe items.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real code: getOTGWValue() gives the same text for ids 0 to 255, old against new.
- [ ] #2 A capture replay gives a byte-identical OpenTherm log and the same REST values, old against new, on the PIC path and on OT-Direct.
- [ ] #3 The REST answers of device info, SAT status and debug are the same from one saved state.
- [ ] #4 The OTGWState constructor is gone from the map, and s_dlBuf is in .bss. tests/test_dallas_labels_ram_copy.py passes.
- [ ] #5 Size: the .ino.bin of the base commit and of this change on that same commit are built and recorded in the ledger with githash, sha256 and bytes. The difference stands next to the calculated 3,300 + 2,050 + 2,000 + 1,350 + 2,048 B. When less than half of that is found, the linker map explains why before anything lands.
- [ ] #6 check_static_ram.py shows no growth.
- [ ] #7 The baseline of TASK-3797 is lowered in the same change.
- [ ] #8 The ledger has a soak line for the binary that lands; one soak may cover all tasks of the same train.
- [ ] #9 python evaluate.py --quick shows no new FAIL and every test that names a changed file or symbol passes.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone from 2.0.0 to 2.0.1. Robert, interactive in the coordinator session, read back 19:20 on 2026-12-24, on the question about the savings that are not built yet: "Alleen de flashtaken". No lane or commit with code for this task was found on that day.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
