---
id: TASK-3266
title: >-
  Telemetry dashboard: process all units one after another, at least 4 runs per
  hour, with run-time statistics
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-04T21:17:00Z'
updated_date: '2026-12-05T08:11:00Z'
labels: []
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1251000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-12-04 (relayed by the coordinator, in substance): data processing for all units one after another, never in parallel, and more often per hour; with more units a run takes longer; keep track of how long processing takes, for statistics; at least 4 times per hour. Read from code (OTGW-dashboard master 2577fe8): one job thread (main.py:19, jobs.py:332-346), one non-blocking lock that skips silently (jobs.py:55-57), pass 2 decodes unit after unit (jobs.py:128-161), runs only at minute 27 and once at start; dash_job_runs has no duration per unit, no skipped counter, no phases (pb_migrations/1764800002:92-102). Found by reading, to be shown by a test: run_forever clears the wake event right before waiting (jobs.py:342), so a request_run() during a run (delete-all, state change) is lost. Design sent to the coordinator first: every 15 min anchored on :27 (:12 :27 :42 :57), one lock, a due run during a run is skipped and counted, retention deletes only at the anchor run, additive migration on dash_job_runs (kind, units, duration_ms, phase_ms, per_unit, skipped_since_last), /api/jobs with last run, mean/p95/max over 24 h, runs per hour, skipped, errors, headroom, and a Processing panel on the Statistics page. No deploy without the coordinator slot and the guard disarm rule.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Plan approved by the coordinator before coding
- [ ] #2 Runs are strictly sequential under one lock; a run due during a run is skipped and counted; a request during a run gets its follow-up run; at least 4 runs per hour; tests red on the old jobs.py (lost wakeup, no counter, no stats) and green on the fix
- [ ] #3 Each run stores start, end, duration, phase times, units processed, per-unit time, skipped count and errors; /api/jobs and a Statistics-page panel show last run, mean/p95/max over 24 h, runs per hour and a headroom line; screenshots with synthetic data
- [ ] #4 Migration and code deployed through the runbook in the coordinator slot with the guard disarm rule; first measured phase split replaces the estimate in the task notes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.
<!-- SECTION:NOTES:END -->
