---
id: TASK-3606
title: >-
  Web UI: replace the SAT inline styles in v2.html with classes (no visual
  change)
status: In Progress
assignee:
  - '@claude-webui'
created_date: '2026-12-20T10:06:08Z'
updated_date: '2026-12-31T08:12:00Z'
labels:
  - ux
  - webui
milestone: 2.1.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/ux/ux_heuristic_review_home_settings_sat_2026-12-20.md
priority: low
ordinal: 3602000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
UX review 2026-12-20 finding 5. v2.html has 77 style attributes; start with the three SAT ones: #satRerunSetup, #satBetaNoticeClose and #satNoData (ADR-091 drift gate). Pure refactor, pixel identical.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The three SAT elements carry no style attribute; the rules live in v2.css as classes using existing tokens
- [ ] #2 Screenshots before and after at 375 px and desktop with synthetic data are identical
- [ ] #3 The count of style attributes in v2.html drops by 3 and the ADR-091 gate stays green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).

2026-12-31 08:11 assigned to Claude-webui as light web work; milestone 2.1.0.
<!-- SECTION:NOTES:END -->
