---
id: TASK-3623
title: >-
  Web UI: tap on the telemetry, simulation and override chips explains their
  state on touch screens
status: To Do
assignee: []
created_date: '2026-12-21T05:03:58Z'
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
