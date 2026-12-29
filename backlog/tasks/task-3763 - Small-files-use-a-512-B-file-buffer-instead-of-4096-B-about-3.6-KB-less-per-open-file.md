---
id: TASK-3763
title: >-
  Small files use a 512 B file buffer instead of 4096 B, about 3.6 KB less per
  open file
status: To Do
assignee: []
created_date: '2026-12-23T15:10:04Z'
updated_date: '2026-12-29T19:44:36Z'
field_updated_at:
  content: '2026-12-29T19:44:36.774Z'
labels:
  - heap
  - storage
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3722000
workflow_history:
  - at: '2026-12-23T15:11:02Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Every opened file gets a 4096 B stdio buffer. Peak per open file, no lasting gain. Start with the two opens in fsWriter.ino; the upload is a separate step, because its out-of-space error then comes at another moment. Source: memory audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local), findings web-rest-12. Figures come from the symbols and from reading the code; nothing was built or measured. Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The buffer size is set directly after a successful open, before any read, write or seek
- [ ] #2 The written files are byte for byte the same
- [ ] #3 Bench: the time to write the SAT files and settings is not noticeably longer; upload time is measured if that part is changed
- [ ] #4 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
