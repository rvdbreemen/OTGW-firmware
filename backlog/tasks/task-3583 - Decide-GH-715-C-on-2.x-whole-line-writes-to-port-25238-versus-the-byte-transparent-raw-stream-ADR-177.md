---
id: TASK-3583
title: >-
  Decide: GH #715 C on 2.x: whole-line writes to port 25238 versus the
  byte-transparent raw stream (ADR-177)
status: To Do
assignee: []
created_date: '2026-12-19T09:17:13Z'
updated_date: '2026-12-29T19:34:50Z'
field_updated_at:
  content: '2026-12-29T19:34:50.266Z'
labels:
  - github
  - port-1x
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1476000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GH #715 C applies to dev in a different form: drainOTRawQueue() writes raw chunks into AsyncSimpleTelnet's 512 B TX ring, which drops overflow bytes, so a client can receive a cut line. ADR-177/TASK-1111 make the stream byte-transparent (no line assembly). Options: (A) line-atomic push in AsyncSimpleTelnet when the chunk ends in LF (check space, drop whole), (B) per-client drop-to-EOL after an overflow, (C) leave as is. Needs a SimpleTelnet main-lineage PR and possibly a superseding ADR. Robert, interactive 09:16 UTC 2026-12-19: "5. A" (port every applicable 1.x fix to 2.x except #715 C, which gets a separate task with the ADR-177 trade-off).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Robert chooses an option, recorded verbatim in the notes.
- [ ] #2 If implemented: a host test shows no partial line after a ring overflow, and the stream stays byte-transparent otherwise.
- [ ] #3 Bench: verified on a 2.x unit by the bench-tester (build ledger line).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).

2026-12-29 triage: GitHub issue #715 was closed by the coordinator as fixed in v1.8.0 (TASK-3444) and v2.0.0 (TASK-3584, GH #715-A port). This 2.1.0 decision task stays outside 2.0.1.
<!-- SECTION:NOTES:END -->
