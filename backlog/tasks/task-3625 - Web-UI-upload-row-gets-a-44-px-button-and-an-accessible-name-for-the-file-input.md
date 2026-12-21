---
id: TASK-3625
title: >-
  Web UI: upload row gets a 44 px button and an accessible name for the file
  input
status: To Do
assignee: []
created_date: '2026-12-21T05:05:25Z'
labels:
  - ux
  - webui
milestone: 2.0.0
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
