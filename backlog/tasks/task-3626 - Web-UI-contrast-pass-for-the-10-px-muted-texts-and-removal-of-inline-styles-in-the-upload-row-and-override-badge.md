---
id: TASK-3626
title: >-
  Web UI: contrast pass for the 10 px muted texts and removal of inline styles
  in the upload row and override badge
status: To Do
assignee: []
created_date: '2026-12-21T05:06:18Z'
labels:
  - ux
  - webui
milestone: 2.0.0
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
