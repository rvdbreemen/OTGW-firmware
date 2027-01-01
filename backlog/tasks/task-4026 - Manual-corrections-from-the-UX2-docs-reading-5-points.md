---
id: TASK-4026
title: Manual corrections from the UX2 docs reading (5 points)
status: To Do
assignee:
  - '@claude-docs'
created_date: '2027-01-01 09:35'
updated_date: '2027-01-01T16:13:00Z'
labels:
  - docs
milestone: 2.0.5
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 09:35: five manual corrections from the UX2 docs reading (points 1-5 in the coordinator message to Claude-docs), docs-only on dev. Point 6: the 2.0.4 text stays, TASK-4018 is in 2.0.5 Fixed. Owner Claude-docs; milestone 2.0.5.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The five manual corrections are applied on dev and the doc tests stay green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 09:37 Claude-docs manual corrections ready: lane/claude-manual-2e-lezing a6b92870e on dev b6d2736ce (5 points EN/NL, docs/manuals + MANUAL.md; manual_generated, flash_menu_label, no_em_dash green; evaluate 0 failed before the last sentence). Land after build 1 (silence window) + evaluate rerun.

2027-01-01 09:52 Claude-docs: evaluate --quick on a6b92870e exit 0, 118 passed, 2 warnings (w5500 header guard; SAT submodule not checked out in her clone), 0 failed; manual_generated, flash_menu_label, no_em_dash green. Lands after the build series; docs/manuals + MANUAL.md only.

2027-01-01 16:12 lands after bench klaar (~19:20); a6b92870e clean on dev.
<!-- SECTION:NOTES:END -->
