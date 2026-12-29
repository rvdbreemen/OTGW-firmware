---
id: TASK-3803
title: 'Flash: smaller Home Assistant discovery tables, same messages, about 7.2 KB'
status: To Do
assignee: []
created_date: '2026-12-24T01:23:17Z'
updated_date: '2026-12-29T19:44:54Z'
field_updated_at:
  content: '2026-12-29T19:44:54.242Z'
labels:
  - flash-size
  - homeassistant
  - mqtt
milestone: 2.1.0
dependencies:
  - TASK-3797
  - TASK-3748
references:
  - OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md
priority: medium
ordinal: 3759000
workflow_history:
  - at: '2026-12-24T01:23:19Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Items A5, A18 and A19, in the same lane as TASK-3748 because one dump proves all of them. Three commits. (a) Pack the rows: sensor row from 28 to 16 B, binary sensor row from 24 to 16 B, with a small side table for the 10 rows that have a template or attributes. The row text in the source stays the same. (b) Replace the two 256-entry index tables by a scan; walk the rows once in the loops over all ids. (c) One shared, noinline publish function instead of one copy per caller. Source: OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md. The sizes are calculated from the 777 image, nothing was built. Not before RC2 is out. Robert, interactive in the coordinator session, read back in the transcript (2026-12-24 02:05, 2026-12-24T01:05:36Z): "Ja, na RC2 in 2.0.0 (Recommended)" on the group of 20 safe items.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A dump of all discovery messages, topics included, before and after is byte-identical.
- [ ] #2 Size: the .ino.bin of the base commit and of this change on that same commit are built and recorded in the ledger with githash, sha256 and bytes. The difference stands next to the calculated 5,550 + 930 + 700 B. When less than half of that is found, the linker map explains why before anything lands.
- [ ] #3 The two index checks in evaluate.py are replaced by a check that the rows of one id stand together, and that check is red on a wrong order.
- [ ] #4 incPublishedTopicCount() stays in every caller (ADR-062).
- [ ] #5 Discovery on the bench: a full run after a restart of Home Assistant takes no longer than before.
- [ ] #6 The baseline of TASK-3797 is lowered in the same change.
- [ ] #7 The ledger has a soak line for the binary that lands; one soak may cover all tasks of the same train.
- [ ] #8 python evaluate.py --quick shows no new FAIL and every test that names a changed file or symbol passes.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone from 2.0.0 to 2.0.1. Robert, interactive in the coordinator session, read back 19:20 on 2026-12-24, on the question about the savings that are not built yet: "Alleen de flashtaken". No lane or commit with code for this task was found on that day.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
