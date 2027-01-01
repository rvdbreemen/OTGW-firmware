---
id: TASK-4002
title: >-
  Update notice follow-ups: layout shift when the bar appears ~30 s after load;
  first-time users without an answer to 'Check for new versions?' never see the
  bar
status: To Do
assignee: []
created_date: '2026-12-31T09:54:00Z'
updated_date: '2026-12-31T19:38:00Z'
labels:
  - webui
  - ux
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 3913000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up ideas from the TASK-3999 UX review (2026-12-31, OMP-Coordinator), not in 2.0.3. (1) Layout shift because the update bar appears about 30 s after load. (2) First-time users who did not answer 'Check for new versions?' see only the old small chip and never the bar. Milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Both points assessed and fixed or consciously accepted with Robert.
- [ ] #2 After loading the page does not shift because of the update bar or the question: a browser test at 375 and 1280 px measures the position of the tabs before and after 30 seconds.
- [ ] #3 A remembered answer with a newer version shows the bar at load, without a request to GitHub.
- [ ] #4 The question is in a bar with the explanation visible and two equally sized buttons of at least 44 px; without yes there is no request to GitHub.
- [ ] #5 Checked at 320, 375 and 1280 px, light and dark, in English, German and Greek.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 10:12 Claude-webui: also role=status for screen readers on the update bar; and the bar appears ~30 s after load and shifts the page down. TASK-3999 test on e2f853639 not run yet (only same lines and node --check); diyless-power-cut-3709 22/22 green.

2026-12-31 10:20 ACs from Claude-ux-designer VOORSTEL.md added. Note: at publication check that releases/v2.0.3/i18n/ is on gh-pages (the web UI looks first in the folder of its own version). Robert's choice: checking stays optional (the question stays).

2026-12-31 19:36 new small UI points for later (2.1.0): At a glance 375 px German (flex:none dot/badge own line), 'measured' at deltaT (also TASK-4009), '35%' instead of '35.00 %'.
<!-- SECTION:NOTES:END -->
