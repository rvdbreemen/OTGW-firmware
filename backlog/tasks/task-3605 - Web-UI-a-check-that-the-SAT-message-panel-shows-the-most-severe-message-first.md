---
id: TASK-3605
title: 'Web UI: a check that the SAT message panel shows the most severe message first'
status: To Do
assignee: []
created_date: '2026-12-20T10:05:19Z'
labels:
  - ux
  - webui
milestone: 2.0.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/ux/ux_heuristic_review_home_settings_sat_2026-12-20.md
priority: low
ordinal: 3601000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
UX review 2026-12-20 finding 6. The five hints in #satMsgs (v2.html ~389-396) have a fixed markup order. First write a test with two or more active messages (room lost, push refused, OT lost, outside missing, CS not delivered) and see whether the order follows severity; change code only if the test shows a real ordering problem.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test activates every pair of messages and records the order shown, with the result in the task notes
- [ ] #2 If the order is wrong for a pair, the test is red on the old code and green after the fix; if all pairs are right, the task closes with the test kept and no code change
- [ ] #3 Severity order is written in the test header (OT lost and outside missing above room lost above CS not delivered above push refused), confirmed by the coordinator before any code change
<!-- AC:END -->
