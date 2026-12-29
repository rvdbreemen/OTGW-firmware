---
id: TASK-3760
title: >-
  device/info and sat/status copy only the state they send, about 1.5 and 1.0 KB
  less per request
status: To Do
assignee: []
created_date: '2026-12-23T15:04:49Z'
updated_date: '2026-12-29T19:44:32Z'
field_updated_at:
  content: '2026-12-29T19:44:32.731Z'
labels:
  - heap
  - web
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3719000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Both answers copy the whole state struct (2480 B). device/info reads no SAT field (1456 B too much); sat/status reads only the SAT part (1024 B too much). Peak per request, no lasting gain. Keep the access path snap->st.<section>, because tests match on that text, and copy at the same point in the handler as now. Lands after TASK-3741, which also touches SATcontrol.ino. Source: memory audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local), findings web-rest-4, web-rest-5, heap-peaks-4, sat-6. Figures come from the symbols and from reading the code; nothing was built or measured. Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The JSON of device/info and sat/status is the same before and after on the same state
- [ ] #2 No field in the response closure reads live state; a test or guard proves it
- [ ] #3 The block limits for 503 stay as they are unless a bench run measures the real need
- [ ] #4 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
