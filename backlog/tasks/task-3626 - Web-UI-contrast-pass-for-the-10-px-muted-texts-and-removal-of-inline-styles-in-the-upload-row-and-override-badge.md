---
id: TASK-3626
title: >-
  Web UI: contrast pass for the 10 px muted texts and removal of inline styles
  in the upload row and override badge
status: In Progress
assignee:
  - '@claude-webui'
created_date: '2026-12-21T05:06:18Z'
updated_date: '2026-12-31T07:33:00Z'
labels:
  - ux
  - webui
milestone: 2.1.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/ux/ux_heuristic_review_home_settings_375_2026-12-21.md
priority: low
ordinal: 3619000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
UX review 2026-12-21 findings 5 and 6. Selectors .hdr-id small, .ble-tag, .mc-cell .lbl, .ble-mac are about 10 px in muted colour; contrast at that size is not checked (WCAG 1.4.3, 4.5:1). Also inline styles at v2.html:103, 880, 881 (ADR-091 drift gate). Contrast needs one measured run.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Contrast ratio of the four selectors in light and dark theme measured and written in the task notes
- [ ] #2 Any selector below 4.5:1 is raised in size or colour token; no wording change
- [ ] #3 The three inline styles are replaced by classes with no visual change; ADR-091 drift gate stays green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).

2026-12-31 07:32 assigned to Claude-webui as light web work.
<!-- SECTION:NOTES:END -->
