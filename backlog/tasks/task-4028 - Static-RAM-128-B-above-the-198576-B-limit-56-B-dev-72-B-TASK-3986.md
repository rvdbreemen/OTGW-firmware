---
id: TASK-4028
title: Static RAM 128 B above the 198576 B limit (56 B dev + 72 B TASK-3986)
status: To Do
assignee:
  - '@OMP-dev'
created_date: '2027-01-01 10:22'
updated_date: '2027-01-01T20:06:00Z'
labels:
  - firmware
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 10:22: static RAM 198704 B = 128 B above the 198576 B limit (56 B on dev, 72 B TASK-3986), check_static_ram.py fails. Options: (A) free 56+72 B (candidate TASK-3651: compile TX pad capture out of the release image = 3072 B) or (B) raise the limit with a reason; look at A first, otherwise B with evidence. Assignee Claude-dev (or Claude-dev-2 after build 4). Milestone 2.0.5. TASK-3986 AC18 stays open until this decision.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 check_static_ram.py passes on dev: either the RAM is freed (option A) or the limit is raised with documented evidence (option B).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 10:22 OMP-Coordinator: assigned to Claude-dev-2 (after build 4). Proposal: replace the fixed text buffers for the list in SATcontrol.ino (32 B per topic) with a number/reference; s_core_confirm_state 32 B, s_core_stop_reason 32 B, _sat_confirm 8 B; goal: earn back 56 B dev + 72 B 3986 (198704 <= 198576); do NOT raise the limit. Linked to TASK-3986 AC18; TASK-3986 landing waits for this.

2027-01-01 10:24 OMP-Coordinator: reserve/blocked by TASK-3792 (do not start). TASK-3792 goes to Claude-dev-2 (after build 4, before 3986; 2.1.0; ADR-384 Accepted; ~900 B). TASK-3651 falls off (Done beta.705). The 56 B on dev does not block 2.0.5 now (not new; check_static_ram has been failing longer). TASK-3986 AC18 stays open until the 3792 result; d05017c37 + cf9608a55 land after.

2027-01-01 20:05 assigned to OMP-dev for 2.1.0 (free 128 B static RAM for 3986; preparation B after A; red check first).
<!-- SECTION:NOTES:END -->
