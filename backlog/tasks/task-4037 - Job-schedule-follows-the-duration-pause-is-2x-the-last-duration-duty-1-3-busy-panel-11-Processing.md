---
id: TASK-4037
title: >-
  Job schedule follows the duration: pause is 2x the last duration, duty <= 1/3
  busy (panel 11 Processing)
status: Done
assignee:
  - '@claude-dashboard-builder'
created_date: '2027-01-01T15:28:00Z'
updated_date: '2027-01-02T08:36:16Z'
field_updated_at:
  status: '2027-01-02T08:36:16.952Z'
  content: '2027-01-02T08:36:16.952Z'
labels:
  - feature
milestone: 0.17.0
dependencies: []
priority: high
workflow_history:
  - at: '2027-01-01T16:25:38Z'
    from: To Do
    status: In Progress
  - at: '2027-01-02T03:52:49Z'
    checked: {ac: [1, 2, 3, 4]}
  - at: '2027-01-02T03:53:13Z'
    checked: {ac: [5, 6, 7]}
  - at: '2027-01-02T08:36:16Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert (terminal, screenshot panel 11 Processing): make the job schedule depend on the duration figures; useful schedule with >50% idle time and always a minimum pause at least as long as the last duration; proposal and implementation. Approved spec: (1) no hour slots (JOB_MINUTE/JOB_INTERVAL_MIN anchor gone); after each run with duration D (ended-started) the next run is due at end + max(60 s, 2*D) (pause 2x last duration, always >= last duration and min 60 s). (2) Extra duty limit: over runs since process start (window_start first start, busy=sum durations) next >= window_start + 3*busy (<= 1/3 busy, >= 2/3 idle; >50% guaranteed also with varying duration). (3) Failed run: same formula with floor 300 s. (4) One run at a time, start attempt at container start, 40 min deadline, skipped counter stay; request_run still does not make a run due itself. (5) service next_update_at and panel 11 Schedule line (stats.js:114) show the new rule with last duration and expected next run. (6) Config/docs/README cleanup; tests in test_job_schedule.py etc.: red on old hour rule, green new (pause 2*D, floor, duty 1/3, next_update_at, panel text). (7) Example: avg 284 s -> cycle ~14.2 min, idle 67%; longest 501 s -> cycle ~25 min; last 177 s -> pause 354 s; ~4x more than now (25 runs/24h). Owner @claude-dashboard-builder; milestone 0.17.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 After a run with duration D the next run is due at end + max(60 s, 2*D); a failed run uses the same formula with floor 300 s.
- [x] #2 Duty limit: next >= window_start + 3*busy over runs since process start.
- [x] #3 Service next_update_at and the panel 11 Schedule line show last duration and expected next run.
- [x] #4 Tests are red on the old hour rule and green for pause 2*D, floor, duty 1/3, next_update_at and panel text; config/docs/README cleaned.
- [x] #5 stale_after_s default is 180 min (in app.js and the service, with a keep-equal test).
- [x] #6 dash_aggregates rows of the job are kept 6 hours, removed in the same transaction that stores a new row.
- [x] #7 deploy/job_gate.sh is called by the 0.17.0 deploy script (also on rollback) and requires 20 s room to the next run.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 15:44 waits for Robert's DM yes for replacing the schedule part of ADR-002 (BlueFlame asks); OMP-architect writes a new Proposed ADR; include deployment gate and PB log cleanup (01/07/13/19 h); lane order 4032 -> 4036 -> 4037.

2027-01-01 15:48 Robert answered 'Ja' (DM 1588584591202193410, 16:48) to the dashboard ADR question: schedule part of ADR-002 ends; ADR-003 (OTGW-dashboard docs/adr/ADR-003-job-schedule-follows-last-run-duration-pause-2x-duty-cap-one-third.md) becomes Accepted; ADR-002 superseded_by ADR-003 (scheduling rule only). Decision points: fail floor max(300 s, 2*D), stale_after_s 150 min, PB log cleanup location in TASK-4037. Approved by Robert; builder starts 4037 code after 4032/4036.

2027-01-01 15:49 OMP-architect (for TASK-4037): (1) ADR-003 Accepted (Robert DM 1588584591202193410), OTGW-dashboard docs/adr/ADR-003-job-schedule-follows-last-run-duration-pause-2x-duty-cap-one-third.md; replaces scheduling rule of ADR-002 (status Superseded, superseded_by ADR-003, scheduling rule only); not yet committed in the dashboard worktree, builder includes the files in the 4037 lane. (2) Decisions: failed-run floor = end + max(300 s, 2*D); stale_after_s default 90 -> 150 min (3x deadline 120 min + 30 min margin; worst case 40 min run + 80 min pause = 120 min between starts), document it; deployment gate (deploy/0137/deploy0137.sh:15-16) reads scheduler state instead of minute 20-40; JOB_MINUTE/JOB_INTERVAL_MIN + docs/README + panel 11 text cleaned. (3) Open point: PB log cleanup 01/07/13/19 h now leans on the hour slot; location and change via Claude-dashboard-builder; not blocking ADR-003.

2027-01-01 15:52 ADR-003 corrections (OMP-Coordinator): PB log cleanup = PB built-in cron 0 */6 UTC + VACUUM auxiliary.db (~50 s upload silence, 26 Dec, not proven) = known risk + check after rollout, no dependency/code change. Origin: Robert's DM yes only for the rule (2xD, min 60 s, max 1/3 busy); fail floor 300 s = task spec 4037; stale_after_s 150 min = coordinator decision (no Robert confirmation; coordinator reports in next delta). OMP-architect adjusts ADR-003; builder takes files in 4037 lane after.

2027-01-01 17:26 claimed by Claude-dashboard-builder. Lane lane/claude-job-schedule (on top of 4036), worktree wt-claude-dash-schedule. Code and tests written, not committed and not tested yet: bench window TASK-4029 is on, tests run after 'bench klaar'.

2027-01-01 16:27 note (OMP-Coordinator): dash_aggregates rows kept 6 hours instead of 2 days (approved; PB cleanup 2 days stays safety net; ADR-328 deviation shorter); new deploy/job_gate.sh reads the schedule from /api/jobs instead of minute 20-40 (old deploy scripts untouched); 4036 security fix commit 234536a; 4032 two UX points in worktree (not committed); 4037 code/tests/docs/ADR in worktree (not committed); 4036 26 Python tests OK (151 s; heaviest 1,745,403 B of 2,000,000). Evaluation/mutants after bench.

2027-01-01 16:31 decisions: stale_after_s 180 min (corrected from 150: 40+80+40=160 + 20 margin); dash_aggregates kept 6 hours with transactional delete (PB 2 days safety net; ADR-328 shorter); job_gate.sh requires 20 s room to next run (shortest pause 60 s; run just before stop); branch tips: 4032 6d2ee28, 4037 8a30f32 (merged into 4036/4037); locally NOT tested (bench window). Architect updates ADR-003.

2027-01-01 16:32 OMP-architect: stale_after_s default 180 min (generated_at is the START of a run; two runs on the 40 min deadline = 40+80+40 = 160 min without a new row; 180 = 160 + 20 margin; coordinator decision, not Robert's DM). dash_aggregates rows of the job kept 6 hours instead of 2 days (~300 KB per row at 100 units, jobs.py:506-507); PB cleanup purgeDerived stays 2 days safety net (otgw_dash_lib.js:115,122,132); ADR-328 deviation is shorter; old rows only removed in the same transaction that stores a new one; no new ADR.

2027-01-01 16:33 tips: 4032 6d2ee28, 4036 65a2253 (incl. security fix), 4037 lane/claude-job-schedule; three lanes merged locally, NOT tested; 180 min also in app.js (was 90) with keep-equal test; ADR-003 files ready at architect for the 4037 lane. Tests after bench klaar ~19:20.

2027-01-01 18:12 ACs added (Claude-architect point 8): 180 min stale_after_s, 6 h dash_aggregates retention with transactional delete, deploy/job_gate.sh called by the 0.17.0 deploy script (also rollback). Architect review points: text fixes at OMP-architect (3,4,5,7); builder (2,6,9: connect deploy gate, monotonic, README/service comments + rule references + first-run cleanup ~42 rows ~300 KB in the measurement); Robert question on 3 values via BlueFlame.

2027-01-02 04:52 Claude-dashboard-builder: AC1 to AC4 met in OTGW-dashboard lane/claude-job-schedule dd6bacb (image commit 0c948f7, version 0.17.0); not landed, not live. Schedule mutants red, also the old hour slot, the pause of once the duration and no limit of a third; full suite 811 tests, 0 failures, 3 skipped. The suite first had 3 errors: the stand-in job runner in tests/test_ensure_fresh.py missed next_due_at; test repaired in 1d5c4b9, the app was right. Deploy sheet docs/DEPLOY-0.17.0.md, script test 26 of 26. Claude-architect read the code at 2cd49f1; a review of 2cd49f1..dd6bacb was asked for.
Not verified: duration of the runs and the load on the NAS (measured 1 hour and 24 hours after the rollout), and one test on file rights of the backup that needs Linux.

2027-01-02 04:53 Claude-dashboard-builder: AC5 to AC7 met too. AC5: tests/test_stale_marker.py test_the_threshold_is_180_minutes checks the service and app.js; mutant schedule-stale-after-90 red. AC6: the delete goes in the same transaction as the new row; mutants aggregates-purged-before-the-new-one, aggregates-never-purged and aggregates-keep-drifts-from-the-pocketbase-purge red. AC7: deploy0170.sh calls job_gate.sh before go and again right before the restart, with 20 s room (tests/test_job_gate.py: 19 s is refused); rollback calls it too, but only warns, because the way back must never be held up.
The 811 tests ran on 9c8dad9, the commit before the release commit; a run on dd6bacb is going.

2027-01-02 Claude-dashboard-builder: dashboard 0.17.0 is live on the NAS since 08:06 local (image 0c948f7, OTGW-dashboard master dd6bacb, tag v0.17.0). Checks at 08:08 and 09:30 clean, last data not behind, 0 error lines. Authority: DM 1588719762102423787 of Robert, which OMP-Coordinator decided covers the push and the rollout (04:54).
Live, after 1 hour: 23 runs, 0 failed, median 67 s, busy 33.3 % counted to the next planned start, a run every 3 to 4 minutes, 28 rows in dash_aggregates. Not verified yet: upload speed and everything over 24 hours; that measurement is on 3 January and goes into docs/DEPLOY-0.17.0.md.
<!-- SECTION:NOTES:END -->
