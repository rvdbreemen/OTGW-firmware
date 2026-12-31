---
id: TASK-3624
title: >-
  Web UI: measure the Monitor matrix cell id at 375 px and raise it to a
  readable size
status: In Progress
assignee:
  - '@claude-ux-designer'
created_date: '2026-12-21T05:04:46Z'
updated_date: '2026-12-31T06:43:00Z'
labels:
  - ux
  - webui
milestone: 2.1.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/ux/ux_heuristic_review_home_settings_375_2026-12-21.md
priority: medium
ordinal: 3617000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
UX review 2026-12-21 finding 2. .mcellq is .55rem (8.8 px) and .5rem (8 px) at 480 px and below with negative letter spacing (v2.css:407, 413). Needs one Chrome measurement first (id length, cell width, 320 and 375 px), then a size change if confirmed. Chrome slot required.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Measured 375 px and 320 px screenshot with synthetic data shows id size and cell width in the task notes
- [ ] #2 If the id is under 11 px, the CSS change brings it to at least 11 px without clipping at 320 px
- [ ] #3 Screenshots before and after attached
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).

2026-12-31 06:42 assigned to Claude-ux-designer (light work while waiting for the test slot).
<!-- SECTION:NOTES:END -->
