---
id: TASK-3607
title: >-
  Web UI: SAT header, move Re-run setup into SAT Settings and replace the tab
  emoji by SVG icons
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-20T10:07:09Z'
updated_date: '2026-12-20T14:57:52Z'
labels:
  - ux
  - webui
milestone: 2.0.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/ux/ux_heuristic_review_home_settings_sat_2026-12-20.md
priority: low
ordinal: 3603000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
UX review 2026-12-20 findings 1 and 2 (placement part). Needs maintainer OK before webui starts: item 1 moves a button. Header keeps title, pill and the Enabled switch. Re-run setup moves to the SAT Settings view with the line 'Starts the setup wizard again; your current settings stay until you finish it' (key h_mon.sat_rerun_setup_hint). Tab emoji replaced by design-system SVG icons.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 SAT header holds only title, pill and the Enabled switch at 375 px and desktop; no wrapping of the switch
- [ ] #2 Re-run setup is a normal button with 44 px height in the SAT Settings view, with the hint line in en, nl, de, el; the wizard starts as before
- [ ] #3 The four SAT view tabs use SVG icons from the design system, no emoji; the aria-hidden wrap from the i18n task stays valid
- [ ] #4 Screenshots before and after at 375 px and desktop with synthetic data in nl and en
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Maintainer OK 2026-12-20: Robert, DM 1584152504852029493 (11:16, relayed by the coordinator): "ja". Question asked (coordinator DM 11:15): Re-run setup moves from next to the Enabled switch into SAT Settings. The label needs-maintainer-ok is removed. The SVG tab icons stay in scope as specced. Builder otgw-webui, after TASK-3608. Placement and strings: OTGW-field-data/_comms/ux/ux_spec_3607_sat_header_2026-12-20.md.
<!-- SECTION:NOTES:END -->
