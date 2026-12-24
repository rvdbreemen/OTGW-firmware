---
id: TASK-3623
title: >-
  Web UI: tap on the telemetry, simulation and override chips explains their
  state on touch screens
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T05:03:58Z'
updated_date: '2026-12-24T00:16:52Z'
field_updated_at:
  content: '2026-12-24T00:16:51.387Z'
  status: '2026-12-24T00:16:52.237Z'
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
workflow_history:
  - at: '2026-12-23T15:44:01Z'
    checked: {ac: [2]}
  - at: '2026-12-23T16:01:33Z'
    checked: {ac: [1, 3, 4]}
  - at: '2026-12-24T00:16:52Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
UX review 2026-12-21 finding 1. hdrTel, hdrSim and aOvrBadge carry their meaning only in title=, which never shows on touch. Proposal: a tap opens the same small details sheet as connStrip with the existing title text as body; no new strings. Changes phone behaviour, so needs Robert's OK.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Tap on hdrTel and hdrSim at 375 px shows its existing title text in the details sheet; tap on aOvrBadge opens its own panel with title, subtitle and rows
- [x] #2 Escape or a tap outside closes the sheet; focus returns to the chip
- [x] #3 Each chip keeps its aria-label; the 19 decorative titles are unchanged
- [x] #4 Screenshot at 375 px (synthetic data) in nl and en attached
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22 otgw-webui: decided by Robert, "A" (DM 1584865445385863321, 2026-12-22 09:29:27 UTC, reply to 1584862417626861682), passed on by the coordinator: a tap on a label opens the details sheet with the explanation, as otgw-ux-designer advised.

2026-12-22 otgw-webui: built on lane/ba-3623 (chips open the help popover on tap, Escape closes the override panel, outside click closes). Committed before any test run; page test header-chip-tap-3623 and area tests still to run.

2026-12-22 otgw-webui, test results on cbb6837fb: 16 area files run, 15 green; the red one is tests/webui/settings-help (28/1: locationlat, locationlon without help text), known and not from this task, repaired by 4d5d7a435 (TASK-3484). Rerun settings-help once both commits are in one tree. header-chip-tap-3623 7/7, 1/6 on 185a4e671.

AC1 changed with Robert's word (interactive, 16:13, 2026-12-23, via the coordinator: "ja, akkoord"). Old text: "Tap on hdrTel, hdrSim and aOvrBadge at 375 px shows its existing title text in the details sheet". Reason: the override badge already opens its own panel.

AC2: Chrome at 375 px, header-chip-tap-3623 9/9 on beta.772; the tap on plain page content was red on the code before the review fixes (focus stayed on main). Evidence: OTGW-field-data/_builds/artifacts-772-8eac85405/chrome/green-3623.log and red-3623.log.

AC1: Chrome on beta.772 at 375 px: a tap on hdrSim and hdrTel shows the title text (header-chip-tap-3623 9/9), the override badge opens its panel with title, subtitle and one row (shots/after.log). AC3: hdrSim, hdrTel and aOvrBadge had no aria-label before and have none now, their name still comes from the text on the chip; the list of title attributes in v2.html is the same in da456c0dc and 8eac85405. AC4: screenshots with synthetic data at 375 px in en and nl, before and after, in OTGW-field-data/_builds/artifacts-772-8eac85405/shots/3623-*.png. On the old page the tap on hdrSim and hdrTel shows nothing.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A tap on the simulation, telemetry and override labels in the header now shows their explanation on a phone. Code 986b921bc, in the public beta v2.0.0-beta.774.

- AC1: Chrome at 375 px, header-chip-tap-3623 9 of 9 on beta.772 (artifacts-772-8eac85405/chrome/green-3623.log). Bench PASS on .76 for the simulation label and the override badge, on .63 for the telemetry label, both at 390 px with touch events (ledger OTGW-field-data/_builds/2.0.0-beta.772+8eac854.md lines 39 and 46).
- AC2: the same Chrome test, red on the code before the review fixes (red-3623.log, ledger line 35).
- AC3: compared da456c0dc with 8eac85405: the list of title attributes in v2.html is the same; the three labels had no aria-label before and have none now, their name comes from the visible text.
- AC4: screenshots with synthetic data at 375 px in en and nl, before and after: artifacts-772-8eac85405/shots/3623-*.png.

Waiver, ledger line 50: the broker check was not noted before the soak of beta.772. Robert, interactive 18:58 on 2026-12-23: "ja, beta.772 mag als reserve uit". Follow-up task: none.
Not tested: a real phone, a browser other than Chrome, and the labels again on beta.774 itself.
<!-- SECTION:FINAL_SUMMARY:END -->
