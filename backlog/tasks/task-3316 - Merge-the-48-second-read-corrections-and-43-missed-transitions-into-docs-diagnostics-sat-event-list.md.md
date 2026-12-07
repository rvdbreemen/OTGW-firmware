---
id: TASK-3316
title: >-
  Merge the 48 second-read corrections and 43 missed transitions into
  docs/diagnostics/sat-event-list.md
status: To Do
assignee: []
created_date: '2026-12-07T09:33:25Z'
labels:
  - sat
  - remote-telemetry
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1285000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-2902. The list holds 126 SAT_EVENT candidates; the second readers found 48 CORRECTIONS (wrong line, trigger, rate or field) and 43 transitions the first readers missed. They are listed in the file but not merged into the rows. Merge them at the then-current origin/dev, have a second reader open the new citations, and keep the file free of known errors.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 All 48 corrections are applied to the rows, each re-opened at file:line on current origin/dev
- [ ] #2 The 43 missed transitions are opened and either added as rows or dropped with a reason
- [ ] #3 A second reader opened every new or changed citation and tried to refute it
<!-- AC:END -->
