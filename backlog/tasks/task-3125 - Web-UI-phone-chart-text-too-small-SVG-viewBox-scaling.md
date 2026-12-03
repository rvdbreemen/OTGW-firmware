---
id: TASK-3125
title: 'Web UI: phone chart text too small (SVG viewBox scaling)'
status: In Progress
assignee:
  - '@claude'
created_date: '2026-11-27T13:37:00Z'
updated_date: '2026-12-03T15:31:00Z'
labels:
  - webui
milestone: 2.1.0
dependencies: []
ordinal: 1034000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On a 375 px phone the Monitor graph SVG (viewBox about 780 units wide) scales to about 0.48, so all chart text (y-axis labels, panel names) renders near 5 px and is unreadable. Seen in the TASK-3052 evidence screenshots (ux review 2026-11-27). Design item: a phone breakpoint with larger text in viewBox units or a narrower viewBox; not a TASK-3052 regression.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 At 375 px chart labels render at 10 px or more on screen
- [ ] #2 No overlap of labels with plotted data at 375 px and 1400 px; screenshots before and after
- [ ] #3 One-file web UI test for the chosen rule
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 16:40 otgw-webui PLAN (coordinator 16:55). Cause: #gstrip is one fixed viewBox of 780 units; at 375 px the card is about 340 px, scale about 0.44, so the 10-unit axis text is about 4.4 px on screen. Rule chosen: a phone layout, switched by the card width (under 560 px), that keeps the 780 viewBox and enlarges text in viewBox units to 23 (about 10 px on screen at scale 0.44) with room made for it: left margin C_X0 34 to 64, lane panels h 18 to 34, panel gaps 14 to 34 (titles above the panel), fewer time labels. The desktop layout stays byte-identical (static markup in v2.html kept). Implementation: the layout variables (C_X0, GPANEL, GPLOT_*, GLANE_Y, viewBox height) become one function graphLayout(phone) applied before renderGraph; the static frame is rebuilt from it in phone mode only. Not done: the SAT control-loop chart (drawPanelChart) is a separate chart; checked after, same fix only if it shares the problem. Tests: one-file webui test with the pure layout rule (label font on screen >= 10 px at 375, desktop unchanged); screenshots at 375 and 1400 with synthetic data before and after. Conflicts: ux-designer's 3 held lanes touch v2.js/css and land first; I rebase onto them before the push. Milestone is 2.1.0 in the task; the coordinator assigned it for today, so I follow that.
<!-- SECTION:NOTES:END -->
