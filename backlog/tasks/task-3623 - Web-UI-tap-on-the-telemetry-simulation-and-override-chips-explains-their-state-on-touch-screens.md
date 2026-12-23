---
id: TASK-3623
title: >-
  Web UI: tap on the telemetry, simulation and override chips explains their
  state on touch screens
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-21T05:03:58Z'
updated_date: '2026-12-22T16:07:18Z'
labels:
  - ux
  - webui
  - needs-maintainer-ok
milestone: 2.0.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/ux/ux_heuristic_review_home_settings_375_2026-12-21.md
priority: medium
ordinal: 3616000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
UX review 2026-12-21 finding 1. hdrTel, hdrSim and aOvrBadge carry their meaning only in title=, which never shows on touch. Proposal: a tap opens the same small details sheet as connStrip with the existing title text as body; no new strings. Changes phone behaviour, so needs Robert's OK.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Tap on hdrTel, hdrSim and aOvrBadge at 375 px shows its existing title text in the details sheet
- [ ] #2 Escape or a tap outside closes the sheet; focus returns to the chip
- [ ] #3 Each chip keeps its aria-label; the 19 decorative titles are unchanged
- [ ] #4 Screenshot at 375 px (synthetic data) in nl and en attached
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22 otgw-webui: decided by Robert, "A" (DM 1584865445385863321, 2026-12-22 09:29:27 UTC, reply to 1584862417626861682), passed on by the coordinator: a tap on a label opens the details sheet with the explanation, as otgw-ux-designer advised.

2026-12-22 otgw-webui: built on lane/ba-3623 (chips open the help popover on tap, Escape closes the override panel, outside click closes). Committed before any test run; page test header-chip-tap-3623 and area tests still to run.

2026-12-22 otgw-webui, test results on cbb6837fb: 16 area files run, 15 green; the red one is tests/webui/settings-help (28/1: locationlat, locationlon without help text), known and not from this task, repaired by 4d5d7a435 (TASK-3484). Rerun settings-help once both commits are in one tree. header-chip-tap-3623 7/7, 1/6 on 185a4e671.
<!-- SECTION:NOTES:END -->
