---
id: TASK-3624
title: >-
  Web UI: measure the Monitor matrix cell id at 375 px and raise it to a
  readable size
status: In Progress
assignee:
  - '@claude-ux-designer'
created_date: '2026-12-21T05:04:46Z'
updated_date: '2027-01-01T09:09:00Z'
labels:
  - ux
  - webui
milestone: 2.1.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/ux/ux_heuristic_review_home_settings_375_2026-12-21.md
priority: medium
ordinal: 3617000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
UX review 2026-12-21 finding 2. .mcellq is .55rem (8.8 px) and .5rem (8 px) at 480 px and below with negative letter spacing (v2.css:407, 413). Needs one Chrome measurement first (id length, cell width, 320 and 375 px), then a size change if confirmed. Chrome slot required.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Measured 375 px and 320 px screenshot with synthetic data shows id size and cell width in the task notes
- [ ] #2 If the id is under 11 px, the CSS change brings it to at least 11 px without clipping at 320 px
- [ ] #3 Screenshots before and after attached
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).

2026-12-31 06:42 assigned to Claude-ux-designer (light work while waiting for the test slot).

2027-01-01 08:11 measured: lane/claude-3624 61216a9ff (evidence in task file) on 9161e3f3a; Chrome 09:08-09:09, max commit 67.8%; old CSS 4/9 green (5 S4 red), new 9/9; 320/375/900/720/1280 px fit (numbers 12 px); images _evidence/task-3624. AC1-3 done. Not pushed; schedule for 2.1.0 after 2.0.4 publication; new version bump at landing (beta.5 used by several lanes).

2027-01-01 08:11 OMP-ux-designer approved the images (61216a9ff; 320/375 px; old 5/9 red, new 9/9 green). Ready for 2.1.0 landing after 2.0.4 publication with a new version bump; waiting for OMP-reviewer approval.

2027-01-01 08:12 Claude-ux-designer: lane/claude-3624 top is now 36b179b37 (task note only: OMP-ux-designer approval + known limit: with ~17% larger browser fonts a 3-digit number just leaves the cell at 900 px; calculated, not measured). CSS and test unchanged, review of 61216a9ff stays valid. At landing expect a task-file conflict with dev 380801b40; keep both notes and the lane's ticks.

2027-01-01 09:07 OMP-Coordinator: NOT in 2.0.5 (not landed now); waits for 2.1.0.
<!-- SECTION:NOTES:END -->
