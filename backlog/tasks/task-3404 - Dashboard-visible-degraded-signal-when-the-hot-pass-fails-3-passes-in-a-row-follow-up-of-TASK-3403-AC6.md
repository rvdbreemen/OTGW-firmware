---
id: TASK-3404
title: >-
  Dashboard: visible degraded signal when the hot pass fails 3 passes in a row
  (follow-up of TASK-3403 AC6)
status: To Do
assignee: []
created_date: '2026-12-11T09:27:41Z'
labels:
  - dashboard
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1338000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3403 AC6, approved by the coordinator on 2026-12-11. In the incident behind TASK-3403 the hot pass (chart data store) failed on every pass for about 50 minutes and nothing on the dashboard showed it; the only trace was the counter hot.fail_streak in /api/jobs. This task adds a visible degraded signal when the hot pass has failed 3 passes in a row. Scope: signal only. The guard and the commit logic stay exactly as they are after TASK-3403 (0.9.6). Depends on TASK-3403 being deployed. Not part of the firmware stable gate (TASK-1740 says dashboard tasks are not).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A test that is red on dashboard 0.9.6 and green on the fix: three failed hot passes in a row set a visible degraded signal; one or two failed passes do not; the first good pass clears it. Quote the test names and the red and green counts.
- [ ] #2 The signal is visible to a person looking at the dashboard, not only to someone reading /api/jobs: a screenshot taken with synthetic data on a test instance shows it set and cleared, and the live dashboard shows no signal while passes succeed.
- [ ] #3 The guard and the commit logic are unchanged: the diff against 0.9.6 touches no guard or commit code, and the files touched are listed in the Final Summary.
- [ ] #4 Deployed under the standing deploy gate with a backup and rollback line and the guard fields equal before and after; PocketBase untouched.
<!-- AC:END -->
