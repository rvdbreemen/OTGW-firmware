---
id: TASK-2961
title: Design-system type scale with a readable floor (UX review F14)
status: Done
assignee:
  - '@claude-ux-designer'
created_date: '2026-11-20T14:32:00Z'
updated_date: '2026-12-31T08:13:30Z'
field_updated_at:
  content: '2026-12-31T08:13:30.551Z'
  status: '2026-12-31T08:13:30.550Z'
labels:
  - ux
  - design-system
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1095000
workflow_history:
  - at: '2026-12-31T08:03:04Z'
    checked: {ac: [1, 2]}
  - at: '2026-12-31T08:13:30Z'
    from: In Progress
    status: Done
    checked: {ac: [3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From the TASK-2952 UX review (docs/reviews/2026-11-20_ux-heuristic-v2-webui/README.md, finding F14). v2.css has 66 font-size declarations below .75rem (12 px), from .55rem (8.8 px) up; examples v2.css:86, v2.css:282, v2.css:825; the SAT->BOILER tag renders at 9 px. Not a WCAG failure (WCAG sets no minimum size); a readability decision for phones and older users. Design task, not a sprint item: owner otgw-architect with otgw-ux-designer, against the ADR-091 drift gate. A later otgw-webui task brings v2.css onto the scale.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A written type scale in the design system: named steps, at most 4 steps below body size, and a 12 px floor for text a user must read
- [x] #2 The decision records which elements may stay below the floor (decorative tags) and why
- [x] #3 A follow-up otgw-webui task exists to bring the web UI onto the scale, with its own font size check in evaluate.py (TASK-3996)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 07:32 assigned to Claude-ux-designer as light UX work.

2026-12-31 Claude-ux-designer: proposal written in docs/design/webui-type-scale.md. It keeps the names and sizes of the --fs-* tokens in ds-tokens.css, which no rule uses today, and adds a 12 px floor (--fs-xxs), four steps below body size, rem instead of px, and a table of what may stay below the floor with the reason (AC 1 and 2). Counted on dev c74100450 origin: 231 font sizes in v2.css, 66 below 12 px, smallest 8 px. Finding for AC 3: the ADR-091 drift gate only checks class names, it stays green on font-size:8px, so the follow-up task needs a check of its own in evaluate.py. ACs stay open until the architect has reviewed the proposal; AC 3 also needs a task id from OMP-Docs. Nothing was looked at in a browser.

2026-12-31 Review by Claude-architect on 885498683 (OTGW-field-data/_comms/task-2961-review-architect-20261231.md): good base, accepted after points 1 to 4 are worked in. All nine points are in now: v2.js in the count (113 places, 21 below 12 px) and in step 1; the Monitor graph on a phone goes from 10.5 to 11 px; a tie between two steps goes up (55 places); no exception for the message matrix; em sizes fail the check; input fields 16 px because of the zoom of Safari on iOS; a test with a browser font size of 20 px; the check gets its own function, ADR-091 does not change and no new ADR is needed. AC 1 and 2: docs/design/webui-type-scale.md. AC 2 speaks of decorative tags; the decision is that those tags are text a user must read, so they stay at 12 px, and the architect agrees. AC 3 stays open: the follow-up is TASK-3996, but this AC names the ADR-091 gate as the check and that gate does not see sizes, so its text has to change first. Not verified: that 12 px fits the matrix at 320 px (measured in TASK-3624); nothing was looked at in a browser.

2026-12-31 09:12 OMP-Coordinator approved the new text of AC 3 (it named the ADR-091 gate, which only sees class names). It replaces the text of c2842b9ef, which asked for the check itself; that check is AC 2 of TASK-3996.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The type scale of the v2 web UI is written down in docs/design/webui-type-scale.md, reviewed by Claude-architect (OTGW-field-data/_comms/task-2961-review-architect-20261231.md). AC 1: section The scale, named --fs-* steps, four below body size, floor 12 px. AC 2: section What may stay below 12 px, with a reason per exception; tags are text a user must read, so they stay at 12 px. AC 3: TASK-3996 exists, with its own font size check in evaluate.py. Document only: no page was changed and nothing was looked at in a browser. That 12 px fits the message matrix at 320 px is still an estimate; TASK-3624 measures it.
<!-- SECTION:FINAL_SUMMARY:END -->
