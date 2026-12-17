---
id: TASK-3266
title: >-
  Telemetry dashboard: process all units one after another, at least 4 runs per
  hour, with run-time statistics
status: Done
assignee:
  - '@claude'
created_date: '2026-12-04T21:17:00Z'
updated_date: '2026-12-17T08:06:30Z'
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

2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for a recorded coordinator approval of the plan in the task file at origin/dev (description, Implementation Notes, Final Summary) and in OTGW-dashboard docs/HANDOFF.md section 15 (master). The description only says "Design sent to the coordinator first"; no approval with time or message id is recorded anywhere I opened. The task has no --plan section. Risk that stays: Process gap only: the shipped design differs from the sent design (no kind/units/phase_ms/per_unit/skipped_since_last columns, HANDOFF.md section 15 says "No PocketBase change"), and there is no record that the coordinator accepted that reduced scope. Proposed follow-up: none || AC2 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Partly evidenced. OTGW-dashboard master: tests/test_job_schedule.py test_runs_never_overlap_by_construction (second run refused while lock held) and test_at_least_four_runs_in_any_hour (gaps all 900 s); tests/test_jobs_wakeup.py (TASK-3265 lost wakeup). Commit c2eaefc: "tests/test_jobs_wakeup.py: red on the old code (1 != 2 builds), green with the flag". Commit c47ba0f: "Tests: test_job_schedule 6, HTTP /api/jobs test (red on old service.py: KeyError interval_min)". NOT met: "a run due during a run is skipped and counted". git grep -i skip over app/dashboard/jobs.py, service.py, the two test files and frontend/assets/stats.js on master finds no skipped counter; HANDOFF.md section 15 lists su Risk that stays: When a run takes longer than 15 minutes (more units, max already 152 s per HANDOFF.md section 22 item 5), due runs are silently dropped and nobody can see how often the 4-per-hour target is actually missed. Proposed follow-up: none || AC3 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Partly evidenced. Commit c47ba0f adds summary_24h to /api/jobs and panel 11 "Processing" in stats.js, with tests/test_frontend_processing.py (2 tests, "red on old stats.js: timeouts") and test_job_schedule Summary tests (avg/max/last duration, ok/failed/unfinished, last_error). NOT met: HANDOFF.md section 15 (master) says "No PocketBase change: the durations come from the existing started_at/ended_at of dash_job_runs. Not stored: the run kind (scheduled or forced) and per-unit timings; they would need a migration." git grep -i for p95, headroom, phase, per_unit in app and frontend/assets on master: no hits for p95, headroom, phase times or per-unit timing (only MAX_BATCHES_PER_UNIT_RUN const Risk that stays: No per-unit or per-phase timing and no p95 or headroom line: as units are added, the operator cannot tell which unit or phase makes a run slow, or how close runs are to the 15-minute interval, until runs start being dropped. Proposed follow-up: none || AC4 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Partly evidenced. HANDOFF.md section 15 (master): the lost-wakeup fix and start-up retry "were deployed as a hotfix on top of c3c3cb9 (branch hotfix/dash-token)"; HANDOFF.md section 22 item 5 records a live measurement against v0.7.1: "the 15-minute job (avg 65 s, max 152 s over 24 h, 33 of 33 ok)", and sections 20 and 21 record the v0.7.0/v0.7.1 image deploys. NOT met: there was no migration (the design's additive dash_job_runs migration was not built), I found no record of the guard disarm rule being applied for this change, and no phase split was measured; the task Implementation Notes hold only the milestone move, no measured phase split. Risk that stays: The estimate in the description (3 to 4 minutes per unit, jobs.py:11 comment) is never checked against a measured phase split, so the decode-cap and schedule assumptions stay unverified as the fleet grows. Proposed follow-up: none

2026-12-07 otgw-docs: reopened from Done to In Review on Robert's interactive choice 'Heropen naar In Review' (09:3x, relayed by the coordinator 09:42, no DM id). Open point: all four ACs are unticked; the shipped design lacks a skipped counter, per-phase and per-unit times, no PocketBase change was made and there is no plan approval record (source: OTGW-field-data/_comms/backlog_close_review_2026-12-07.md).

Superseded (Robert, interactive 09:06): "TASK-3263, TASK-3265, TASK-3266, TASK-3271 en TASK-3434 blijven Done omdat de dashboard-release 0.10.1 ze vervangt; wat daar niet bewezen is, laat ik vallen." Drafted by the coordinator, adopted by Robert as his own via the option 'Ja, zin is van mij'. Closed 2026-12-14 as superseded or landed in 0.10.1 (commit 0d14fe627). Open ACs stay unticked: AC1 AC2 AC3 AC4. Evidence lives in the dashboard repo (docs/EVIDENCE-0.9.9-stats-window.md, HANDOFF.md section 15, VERSIONS.md); not re-verified today. Status stays Done, no AC ticked. Risk that stays: the open ACs are dropped without per-AC proof.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: HANDOFF section 22 item 5, commits c47ba0f 4bcb3d4 c2eaefc, tests present Commits: c47ba0f, 4bcb3d4, c2eaefc. Reason: 15-minute schedule, run statistics and Processing panel merged (c47ba0f) and live: HANDOFF section 22 quotes the live job every 15 min, 33 of 33 ok. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->

## Closure

Superseded 2026-12-14 by TASK-3439 (ADR-002): the job runs once an hour and a busy slot is skipped; the "at least 4 runs per hour" requirement is withdrawn.
