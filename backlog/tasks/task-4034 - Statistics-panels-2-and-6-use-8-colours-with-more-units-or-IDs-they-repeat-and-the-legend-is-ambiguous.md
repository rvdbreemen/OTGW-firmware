---
id: TASK-4034
title: >-
  Statistics panels 2 and 6 use 8 colours; with more units or IDs they repeat
  and the legend is ambiguous
status: To Do
assignee:
  - '@claude-dashboard-builder'
created_date: '2027-01-01 15:04'
updated_date: '2027-01-02T00:04:00Z'
labels:
  - ux
milestone: 0.17.0
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 15:03: panels 2 and 6 of the Statistics page use 8 colours; with more units or IDs they repeat and the legend becomes ambiguous (categorical colours should not repeat). UX/builder choose an unambiguous solution (colour series/pattern/extra label). After TASK-4032, no rush. Owner @claude-dashboard-builder; UX review @OMP-ux-designer. Milestone 0.17.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Panels 2 and 6 keep the legend unambiguous with more units or IDs than 8 (no repeating categorical colour without another cue).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 16:15 OMP-Coordinator: in panel 9 MQTT down and Crash both have a red swatch in the legend while the mark in the graph differs (dot vs cross) -> include in the solution.

2027-01-02 00:03 OMP-Coordinator approved panel 1 text (20:45): 'a stronger colour means more batches in that hour' instead of 'darker means more'. UX reminds of it.
<!-- SECTION:NOTES:END -->
