---
id: TASK-3604
title: >-
  Web UI: SAT title, Settings search label and aria-hidden emoji get proper i18n
  keys and accessible names
status: To Do
assignee: []
created_date: '2026-12-20T10:04:37Z'
updated_date: '2026-12-21T05:07:04Z'
labels:
  - ux
  - webui
milestone: 2.0.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/ux/ux_heuristic_review_home_settings_sat_2026-12-20.md
priority: low
ordinal: 3600000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
UX review 2026-12-20 findings 2, 3 and 4. Strings and aria only, no placement change. New keys: h_mon.sat_title (text 'SAT · Smart Autotune Thermostat', product name stays in nl/de/el), h_set.search_label ('Search settings'). Emoji in the four SAT view tab buttons (v2.html:361-364) wrapped in aria-hidden spans.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 v2.html sat-title carries data-i18n=h_mon.sat_title and the key exists in en, nl, de, el
- [ ] #2 Settings search input has an accessible name from h_set.search_label that stays when the field holds a value, in en, nl, de, el
- [ ] #3 The emoji in the four SAT view tabs are inside aria-hidden spans; the visible tab look is unchanged
- [ ] #4 Host test red on current v2.html (no key, no label, emoji not hidden) and green on the fix; i18n-lang and i18n-no-hardcoded stay green
- [ ] #5 Search inputs logSearch, valSearch and statsSearch (v2.html:526, 557, 578) also get an accessible name from a new key each (or one shared 'Filter' label), in en, nl, de, el
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-21 UX review 3 (OTGW-field-data/_comms/ux/ux_heuristic_review_home_settings_375_2026-12-21.md) finding 4: three more search fields have a placeholder only; AC #5 added. Strings and aria only.
<!-- SECTION:NOTES:END -->
