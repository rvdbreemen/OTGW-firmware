---
id: TASK-4073
title: >-
  Backend dashboard: job runs stay under the request limit of PocketBase, and a
  failed run is always shown
status: To Do
assignee:
  - '@claude-dashboard-builder'
created_date: '2027-01-02T16:07:00Z'
updated_date: '2027-01-02T19:40:35Z'
field_updated_at:
  content: '2027-01-02T19:40:35.626Z'
labels:
  - dashboard
milestone: 2.1.0
dependencies: []
priority: medium
workflow_history:
  - at: '2027-01-02T19:26:21Z'
    checked: {ac: [2, 3]}
  - at: '2027-01-02T19:40:33Z'
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found on live 0.17.0 on 2 January 2027: 7 job runs and 1 hot pass failed between 15:04 and 17:02 local with '429 Too Many Requests'. The calls hour-stats and commit share one PocketBase limit of 120 requests per 60 s. A run of under a minute with 24 units plus the hot pass goes just over it. /api/jobs does not show these runs, because the line of the failed run is refused too. Dashboard code only; the limit in PocketBase stays. Evidence: claude-legacy/handoff/release-0170/FINDING-429.md. Owner @claude-dashboard-builder; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The calls of the job and the hot pass together stay under 100 in any 60 s; what a user clicks and the disk guard do not wait, but count (test red on the old code).
- [x] #2 a call refused with 429 is tried again after a wait, and the run succeeds (test red on the old code).
- [x] #3 a failed run is always in /api/jobs, also when its own line was refused at first (test red on the old code).
- [ ] #4 measured on the NAS after the rollout: 24 h without a job run that failed on 429, counted in the container log.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 19:26 Robert DM 1588986768068448538: dashboard rollout can be done now; no 24-hour measurement has to be waited for (entry 752).

2027-01-02 19:26: Robert gave the explicit order to roll the dashboard out now (DM 1588986768068448538; entry 752). Builder runs 0.18.0 on the NAS; master pushed to 6ee5ea3.

Dashboard 0.18.0 (image 9b75d56) is live on the NAS since 2027-01-02 19:40. First 34 minutes: 6 job runs and 26 hot passes, none failed, and no request refused with 429. 0.17.0 had 7 job runs and 1 hot pass refused on 2 January between 15:04 and 17:02. Criterion 4 stays open: the 24 hours run until 2027-01-03 19:41. Source: docs/DEPLOY-0.18.0.md in OTGW-dashboard, commit d6fd529, tag v0.18.0, both pushed on 2027-01-02.

Evidence from Claude-dashboard-builder, run again by Claude-docs on 2027-01-02 at 20:24: tests/test_request_limit.py, 11 tests, old code = app of 2eeb876, new code = tag v0.18.0. Criterion 2: test_a_refused_commit_and_hour_stats_are_tried_again, old FAIL (PocketBase answered 429), new OK. Criterion 3: test_a_failed_run_is_shown_and_stored_later, old FAIL (0 != 2), new OK. In this second run test_every_commit_lands_once gave an ERROR on both, because no PocketBase binary was set there; the builder reports it OK on the new code against PocketBase 0.43.1.

Criterion 1 is not ticked. test_the_calls_together_stay_under_100_a_minute: old FAIL (150 not less than 100), new OK, but that holds for the background work. What a user clicks (delete, pause) and the guard do not wait and do count, so many clicks can pass 100 in 60 s. PocketBase refuses above 120. The criterion says "any 60 s", so either its text changes or the clicks wait too.

Criterion 1, proposal of Claude-docs and OMP-Coordinator of 2027-01-02, 20:29: limit the text to the background work of the dashboard, because PocketBase refuses only above 120. It makes the criterion less strict after the measurement, so it waits for the yes of Robert. Until then text and tick stay as they are.

Criterion 1: text changed and ticked. Robert, Discord DM 1589004187830714532, 2027-01-02 20:35: "akkoord", a reply to the question with this text (DM 1589003751451132068; the reply was confirmed by OMP-BlueFlame). Evidence: test_the_calls_together_stay_under_100_a_minute, old FAIL (150 not less than 100), new OK, run by the builder and again by Claude-docs. test_two_threads_share_the_limit, old FAIL (150), new OK; that test allows up to 110, so the builder repeated it 15 times at 20:32: highest count 95 in 60 s. test_what_a_user_clicks_does_not_wait_but_counts: new OK. Criterion 4 stays open until 2027-01-03 19:41.
<!-- SECTION:NOTES:END -->
