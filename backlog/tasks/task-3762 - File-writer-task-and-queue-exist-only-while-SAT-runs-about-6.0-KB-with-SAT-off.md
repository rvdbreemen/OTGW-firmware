---
id: TASK-3762
title: >-
  File writer task and queue exist only while SAT runs, about 6.0 KB with SAT
  off
status: To Do
assignee: []
created_date: '2026-12-23T15:09:04Z'
updated_date: '2026-12-29T19:44:35Z'
field_updated_at:
  content: '2026-12-29T19:44:35.344Z'
labels:
  - heap
  - sat
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3721000
workflow_history:
  - at: '2026-12-23T15:10:04Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Only SAT files go through the fswriter task, but the task and its queue exist with SAT off too. The mount check that now runs in that task needs a place first. No change in what SAT does. Source: memory audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local), findings tasks-stacks-2. Figures come from the symbols and from reading the code; nothing was built or measured. Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The file system mount check still works with SAT off
- [ ] #2 The task is made once, from the loop task only, and is never deleted; the queue is visible only after the task exists
- [ ] #3 Tests cover: SAT on at run time, MQTT takeover, SAT off through REST, a file system OTA and a failed late start
- [ ] #4 Bench: free heap with SAT off before and after
- [ ] #5 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
