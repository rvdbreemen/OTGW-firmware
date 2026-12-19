---
id: TASK-3512
title: >-
  Docs: VTherm 13.0 addendum to the November VTherm comparison (lessons
  re-checked, slope window detection stays out)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-17T17:48:00Z'
updated_date: '2026-12-17T17:54:00Z'
labels:
  - docs
  - sat
dependencies: []
modified_files:
  - docs/sat/vtherm-comparison-2026-11-13.md
priority: low
ordinal: 1417000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Items 3 and 4 of the 2026-12-17 VTherm comparison report. Add a dated addendum to docs/sat/vtherm-comparison-2026-11-13.md: what changed in VTherm 13.0.0-alpha1 (c269d8a) since the November comparison, status of lessons 1-6 (TASK-1880..1884, ADR-259), the new lessons and their tasks (TASK-3507..3510), the ErP 811/2013 control-class view, and the reaffirmed decision to leave slope-based window detection out (lesson 7) with its reason.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Addendum in docs/sat/vtherm-comparison-2026-11-13.md with citations at VTherm c269d8a and links to TASK-3507..3510
- [x] #2 Lesson 7 (slope window detection) recorded as still not proposed, with the PWM false-positive reason
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: addendum appended to docs/sat/vtherm-comparison-2026-11-13.md (commit 2fde9da63), cites VTherm 13.0.0-alpha1 at c269d8a and links TASK-3507..3510. AC2: lesson 7 (slope-based window detection) recorded as still not proposed: under SAT PWM the room temperature falls during every off phase, which would look like an open window (same reason as TASK-1879). Docs-only, no build needed.
<!-- SECTION:FINAL_SUMMARY:END -->
