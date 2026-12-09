---
id: TASK-3347
title: 'Web UI: the fourth SAT view tab ''SAT Settings'' is off screen at 375 px'
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-09T23:31:12Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1300000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by the ux-designer (PROPOSAL.md section 11 B, compare-phone-375.png): at 375 px the .sat-views strip (v2.css, overflow-x:auto) shows Thermostat, Control and half of Technical; the fourth tab 'SAT Settings' is outside the visible strip and nothing but the edge fade tells a phone user it exists. Observation only, not measured on a real phone. Candidate fixes: shorter sub-labels, or the same wrap treatment as the SAT rail (step 1 of the rail task).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Red first: on origin/dev at 320, 375 and 390 px the SAT Settings tab lies outside the visible strip (getBoundingClientRect against the strip), with screenshots
- [ ] #2 All four SAT view tabs are visible and tappable at 320, 375 and 390 px without sideways scrolling (wrap or shorter labels: the choice and the screenshots in the notes), nothing overflows between 899 and 1280 px, in en, nl, de and el
- [ ] #3 The neighbour webui tests that read .sat-views or the view buttons stay green and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->
