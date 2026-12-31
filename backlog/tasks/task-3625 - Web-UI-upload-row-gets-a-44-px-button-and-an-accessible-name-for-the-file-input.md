---
id: TASK-3625
title: >-
  Web UI: upload row gets a 44 px button and an accessible name for the file
  input
status: In Progress
assignee:
  - '@claude-webui'
created_date: '2026-12-21T05:05:25Z'
updated_date: '2026-12-31T07:05:00Z'
labels:
  - ux
  - webui
milestone: 2.1.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/ux/ux_heuristic_review_home_settings_375_2026-12-21.md
priority: low
ordinal: 3618000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
UX review 2026-12-21 finding 3. v2.html:879-881: Upload button has inline min-height:38px; the file input fsFile has only the fieldset legend as context. Widen the 44 px .fs-btn rule (v2.css:685) to this row and give fsFile an aria-label from the legend key plus 'file'.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Upload button is 44 px high at 375 px and has no inline min-height
- [ ] #2 fsFile has an accessible name in en, nl, de, el
- [ ] #3 Host test red on current v2.html and green on the fix; i18n gates stay green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).

2026-12-31 07:04 assigned to Claude-webui as light web work.
<!-- SECTION:NOTES:END -->
