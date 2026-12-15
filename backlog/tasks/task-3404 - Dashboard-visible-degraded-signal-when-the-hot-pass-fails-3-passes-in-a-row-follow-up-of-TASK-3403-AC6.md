---
id: TASK-3404
title: >-
  Dashboard: visible degraded signal when the hot pass fails 3 passes in a row
  (follow-up of TASK-3403 AC6)
status: Done
assignee: []
created_date: '2026-12-11T09:27:41Z'
updated_date: '2026-12-14T21:01:18Z'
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
- [x] #1 A test that is red on dashboard 0.9.6 and green on the fix: three failed hot passes in a row set a visible degraded signal; one or two failed passes do not; the first good pass clears it. Quote the test names and the red and green counts.
- [x] #2 The signal is visible to a person looking at the dashboard, not only to someone reading /api/jobs: a screenshot taken with synthetic data on a test instance shows it set and cleared, and the live dashboard shows no signal while passes succeed.
- [x] #3 The guard and the commit logic are unchanged: the diff against 0.9.6 touches no guard or commit code, and the files touched are listed in the Final Summary.
- [x] #4 Deployed under the standing deploy gate with a backup and rollback line and the guard fields equal before and after; PocketBase untouched.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-docs, deploy status relayed by the coordinator (live version and health read read-only by the coordinator): dashboard 0.9.7 with the degraded signal is deployed (image 5800fae, recreate 2026-12-11T10:03:06Z to 10:04:23Z). /healthz 200 ok true hot_degraded false hot_fail_streak 0; /api/jobs hot passes 1, failed 0, degraded false, degraded_after 3. Build evidence as reported by dashboard-builder, not re-run by otgw-docs: tests red first (4 FAIL), 12 mutants RED, suite 286 + 75 OK, node 16 + 7, Dockerfile test stage 17 OK, tarball built twice identical. Rollback: DASH_TAG=ac9b98b. Still to come: the 10-pass proof (the coordinator expects it later this morning), then dashboard-builder pushes lane/task-3354 and tags v0.9.7 only on the coordinator's go. No AC ticked here.

2026-12-11 otgw-docs, relayed from dashboard-builder via the coordinator (live version and health verified by the coordinator, not by otgw-docs): the 10-pass proof of dashboard 0.9.7 (image 5800fae): 10 hot passes with 0 failed, fail_streak 0 and degraded false, later 12 passes with 0 failed; a watch of 180 ticks with 0 non-200 answers and the slowest healthz 0.15 s. Pushed lane/task-3354 7d67af5..0a175d7 and tag v0.9.7 (the repository was private before and after); the master fast-forward is approved. Nothing ticked here.
<!-- SECTION:NOTES:END -->

## Closure

Closed 2026-12-14: landed and live. `hot_degraded`/`hot_fail_streak` in /api/jobs and /healthz; a signal only.


### AC audit 2026-12-15

AC1/AC3/AC4 met: tests and mutants for hot_degraded/hot_fail_streak, guard/commit untouched, deployed 0.9.7. AC2 is NOT met: the dashboard UI has no hot-pass degraded signal; `frontend/assets/stats.js` shows the job-run `job.degraded` (TASK-3439), not `hot.degraded`. The task said "not only /api/jobs". Status reopened to In Review for the visible signal.

### Resolution 2026-12-16

AC2: stats page banner `#hotstate` plus Processing row from `/api/jobs.hot`; `test_frontend_hot_signal` (set with streak 3, hidden when clear), mutant `hot-signal-not-shown` RED; screenshots `docs/screens/3404-hot-degraded-{set,cleared}.png`; live 0.12.1 (`188c873`) shows the element attached and hidden with `hot.degraded false`. Status Done.