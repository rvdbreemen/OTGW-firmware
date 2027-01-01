---
id: TASK-4037
title: >-
  Job schedule follows the duration: pause is 2x the last duration, duty <= 1/3
  busy (panel 11 Processing)
status: In Progress
assignee:
  - '@claude-dashboard-builder'
created_date: '2027-01-01T15:28:00Z'
updated_date: '2027-01-01T18:12:00Z'
labels:
  - feature
milestone: 0.17.0
dependencies: []
priority: high
field_updated_at:
  status: '2027-01-01T16:25:38.011Z'
  content: '2027-01-01T16:25:38.011Z'
workflow_history:
  - at: '2027-01-01T16:25:38Z'
    from: To Do
    status: In Progress
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert (terminal, screenshot panel 11 Processing): make the job schedule depend on the duration figures; useful schedule with >50% idle time and always a minimum pause at least as long as the last duration; proposal and implementation. Approved spec: (1) no hour slots (JOB_MINUTE/JOB_INTERVAL_MIN anchor gone); after each run with duration D (ended-started) the next run is due at end + max(60 s, 2*D) (pause 2x last duration, always >= last duration and min 60 s). (2) Extra duty limit: over runs since process start (window_start first start, busy=sum durations) next >= window_start + 3*busy (<= 1/3 busy, >= 2/3 idle; >50% guaranteed also with varying duration). (3) Failed run: same formula with floor 300 s. (4) One run at a time, start attempt at container start, 40 min deadline, skipped counter stay; request_run still does not make a run due itself. (5) service next_update_at and panel 11 Schedule line (stats.js:114) show the new rule with last duration and expected next run. (6) Config/docs/README cleanup; tests in test_job_schedule.py etc.: red on old hour rule, green new (pause 2*D, floor, duty 1/3, next_update_at, panel text). (7) Example: avg 284 s -> cycle ~14.2 min, idle 67%; longest 501 s -> cycle ~25 min; last 177 s -> pause 354 s; ~4x more than now (25 runs/24h). Owner @claude-dashboard-builder; milestone 0.17.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After a run with duration D the next run is due at end + max(60 s, 2*D); a failed run uses the same formula with floor 300 s.
- [ ] #2 Duty limit: next >= window_start + 3*busy over runs since process start.
- [ ] #3 Service next_update_at and the panel 11 Schedule line show last duration and expected next run.
- [ ] #4 Tests are red on the old hour rule and green for pause 2*D, floor, duty 1/3, next_update_at and panel text; config/docs/README cleaned.
- [ ] #5 stale_after_s default is 180 min (in app.js and the service, with a keep-equal test).
- [ ] #6 dash_aggregates rows of the job are kept 6 hours, removed in the same transaction that stores a new row.
- [ ] #7 deploy/job_gate.sh is called by the 0.17.0 deploy script (also on rollback) and requires 20 s room to the next run.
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
<!-- SECTION:NOTES:END -->
