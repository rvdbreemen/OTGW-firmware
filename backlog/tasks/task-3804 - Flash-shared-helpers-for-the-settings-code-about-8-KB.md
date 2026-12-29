---
id: TASK-3804
title: 'Flash: shared helpers for the settings code, about 8 KB'
status: To Do
assignee: []
created_date: '2026-12-24T01:23:19Z'
updated_date: '2026-12-29T19:44:55Z'
field_updated_at:
  content: '2026-12-29T19:44:55.995Z'
labels:
  - flash-size
  - settings
  - rest-api
milestone: 2.1.0
dependencies:
  - TASK-3797
references:
  - OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md
priority: medium
ordinal: 3760000
workflow_history:
  - at: '2026-12-24T01:23:20Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Items A10, A11 and A12: the settings code repeats the same instructions at every setting. Three commits. (a) EVALBOOLEAN becomes a wrapper around one noinline function; the name stays, because tests use it. (b) Small noinline helpers for floats, whole numbers and IP addresses, and one dispatcher for the simple SAT POST routes. WiFi address fields accept an empty value, Ethernet fields refuse it: keep that difference. (c) One spelling per setting name: 159 names are stored twice. The name is written in lower case while the answer is made. Source: OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md. The sizes are calculated from the 777 image, nothing was built. Not before RC2 is out. Robert, interactive in the coordinator session, read back in the transcript (2026-12-24 02:05, 2026-12-24T01:05:36Z): "Ja, na RC2 in 2.0.0 (Recommended)" on the group of 20 safe items.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 GET /api/v2/settings and settings.ini are byte-identical before and after, with every setting on a value that is not the default.
- [ ] #2 Every setting is written through POST with a normal, a too low, a too high and an empty value; old and new give the same answer and store the same value.
- [ ] #3 Size: the .ino.bin of the base commit and of this change on that same commit are built and recorded in the ledger with githash, sha256 and bytes. The difference stands next to the calculated 3,100 + 2,600 + 2,250 B. When less than half of that is found, the linker map explains why before anything lands.
- [ ] #4 The baseline of TASK-3797 is lowered in the same change.
- [ ] #5 The ledger has a soak line for the binary that lands; one soak may cover all tasks of the same train.
- [ ] #6 python evaluate.py --quick shows no new FAIL and every test that names a changed file or symbol passes.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone from 2.0.0 to 2.0.1. Robert, interactive in the coordinator session, read back 19:20 on 2026-12-24, on the question about the savings that are not built yet: "Alleen de flashtaken". No lane or commit with code for this task was found on that day.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
