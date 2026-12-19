---
id: TASK-3578
title: >-
  feat-2.0.0: port TASK-3474 (1.x, GH #710) — keep T/B and R/A pairing when a
  PIC status line arrives between them
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-19T09:16:57Z'
updated_date: '2026-12-19T09:32:38Z'
labels:
  - github
  - port-1x
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1471000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GH #710 applies to dev: OTGW-Core.ino processOT() calls flushDelayedOTframe() for every non-frame line (if (!isOTframe) flushDelayedOTframe();), so a PIC status/echo line between a T frame and its R answer breaks the pairing and the gateway-substitution check. Port the 1.x park-and-defer fix (TASK-3474). Watch the satPm25NoteFrame pairing. Robert, interactive 09:16 UTC 2026-12-19: "5. A" (port every applicable 1.x fix to 2.x except #715 C, which gets a separate task with the ADR-177 trade-off).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Non-frame lines that arrive while a held T/B frame is younger than 500 ms are parked (bounded) and processed after the pair, keeping log order.
- [ ] #2 Host test compiles the real processOT path: fails on origin/dev, passes on the fix.
- [ ] #3 Bench: verified on a 2.x unit by the bench-tester (build ledger line).
<!-- AC:END -->
