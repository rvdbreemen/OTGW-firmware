---
id: TASK-3457
title: >-
  Dashboard: a failed aggregate run must not leave last_seen or the last batch
  display stale for hours (and an emptied aggregate must say so)
status: Done
assignee:
  - '@claude-dashboard-builder'
created_date: '2026-12-16T09:30:13Z'
updated_date: '2027-01-01T10:34:59Z'
field_updated_at:
  content: '2027-01-01T10:34:59.657Z'
  status: '2027-01-01T10:34:59.657Z'
labels:
  - dashboard
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1377000
workflow_history:
  - at: '2027-01-01T10:34:59Z'
    from: In Progress
    status: Done
    checked: {ac: [1, 2, 3, 4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found 2026-12-16 while checking a tester report that a unit looked silent for 2 h 15 min on the dashboard although the server had every batch in time. Read-only measurements, unit shortened to 4 characters (suyy): PocketBase held 1211 batches with t0 06:29Z-08:43Z, created 4-42 s after t0 (median 9 s), 134-137 per 15 min with no gap. The dashboard showed the unit as silent because last_seen and the unit figures come only from the aggregate row (dash_aggregates, one blob per job run, built from hour-stats) and not from the hot pass: jobs.py _build sets last_seen = max last_created of the hourly rows. The hourly run of 07:27Z failed (PBTimeout in hour-stats, 31 s), the run before ended 06:30Z, the next ok run was 08:27Z (ended 08:31Z). So the aggregate (and last_seen, first_seen, the 24 h figures, the day strip) stayed at the 06:27Z state until 08:31Z, about 2 h at the end of that window; a viewer at 08:43Z with a last_seen of about 06:2xZ would see 2 h 15 min. The stale flag only turns on above stale_after_s = 2 h (config.py), so the page did not even carry a marker for most of that time. The hot pass (every 75 s) was healthy: its watermark for the unit was current to within 2 minutes (09:26Z at 09:27Z). A second case of the same display problem, also read-only: delete-all and delete-day empty dash_aggregates on purpose (TASK-3408, no deleted data on the pages for an hour); until the next hourly slot /api/units answers 0 units, generated_at null, stale true, refresh_requested true (observed 09:21Z to at least 09:29Z after a delete-all of a test unit). Even without a failed run the figure can be up to an hour old by design (ADR-002).

NOT verified: the exact last_seen value the tester saw (not read at the time; the aggregate row of 06:27Z was overwritten); that the browser used /api/units and not another route; whether the failed run left nothing partial (the run is one commit per unit since ADR-002, so units committed before the failure kept their rows: not read).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Red test first: on a synthetic failed run (hour-stats timeout) last_seen of a unit that kept uploading is more than 1 h older than its newest stored batch while the page shows stale false; the same test is green after the fix
- [x] #2 After one failed run the display either recovers last_seen (and the last batch figure) from a source that is current to the hot pass, or carries a stale marker shown to the viewer within one missed slot; stale_after_s of 2 h is no longer the only signal (tests)
- [x] #3 After delete-all or delete-day the unit pages and /api/units say updating (generated_at null, next slot time) instead of an empty unit list, and the list is back after the next run (test on the real PocketBase harness)
- [x] #4 Evidence: the failed-run repro before and after, with counts and commands, synthetic data only; what was NOT verified is marked; no deploy without the coordinator go
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Reproduce on a synthetic failed run (real PocketBase harness, synthetic units): run ok, make the next hour-stats call time out, show last_seen and generated_at stay at the old values and stale false for up to 2 h.
2. Decide with the coordinator which of: last_seen from the hot pass watermark (rl:) or the newest dash_hot chunk, which is current to 75 s; a stale marker driven by the age of the last OK run (generated_at is only written on success) well below 2 h, for example 1 missed slot; retry of the failed unit in the next hot tick. No design here.
3. Same check for the empty aggregate after delete-all/delete-day: the pages should say updating with the time of the next slot, not show a unit list of 0.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).

2026-12-31 06:54 assigned to Claude-dashboard-builder as next task (after 0.15.0 preparation; no heavy tests until Q36/go).

Built on OTGW-dashboard lane/claude-last-data d621c13 (not in 0.15.0, not pushed): last data comes from the 75 s pass, the hourly figures keep their own age (marker after 90 minutes). Light tests green, red before. Open for every AC: the tests with a real PocketBase and with Chrome, the frontend mutants, the full suite and the screenshots; they wait for the test slot.

2026-12-31 22:35 Claude-dashboard-builder: now part of dashboard 0.16.0, image commit 8f1a577, tests on 8cbb5e5 (lane/claude-last-data, local only, not live). Evidence so far (synthetic data, test slot 17:41 to 18:30): 38 tests of the five changed modules green on 8cbb5e5, with a real PocketBase and Chrome; 14 red on the 0.15.0 code, among them the failed run: last_seen 82 minutes behind the newest batch (AC1). Review 7a683f7..8cbb5e5 APPROVE (12:59). NOT run yet: 27 mutants, after images, full suite, page time on the NAS. No AC ticked. Way back and steps: docs/DEPLOY-0.16.0.md in OTGW-dashboard.

2026-01-01 01:03 Robert: dashboard 0.16.0 may go out now, before the 2.0.4 publication; Claude-dashboard-builder starts the test round now; after green/review deploy only the dashboard container (Q46=Ja, rollback d0e9609).

2027-01-01 01:53 dashboard 0.16.0 test round GREEN (suite 768 OK/3 skip, test_nas_run 9/9, 29/29 mutants red, 40/40 images, OMP-reviewer OK); DEPLOY-GO given (Q46=Ja; Robert 'mag nu al'); only the dashboard container, rollback 0.15.0 d0e9609; GitHub push needs a separate Robert yes.

2027-01-01 03:36 (04:35 local) Claude-dashboard-builder: 0.16.0 DEPLOY-GO stands but rollout waits on NAS gate - 25 measurements 02:54-04:31 load 6.3-18.5 (limit 3.5), two Plex transcoders ~480% CPU (new tasks, other pids than 02:54); nothing copied/built/changed, live 0.15.0 d0e9609. Watcher every 4 min until ~10:35; start only <=3.0 in allowed window (not min 20-40, not hours 07/13/19, not around 04:47). NAS reading 05:17 (TASK-3963 AC4) shifts too while above 6.

2027-01-01 11:35 Claude-dashboard-builder: dashboard 0.16.0 (image 8f1a577, sheet e697b10, OTGW-dashboard lane/claude-last-data, not on GitHub yet) is live on the NAS since 10:48 local. Robert let the load limit go himself (DM 1588492211245547633, 10:40). Evidence per AC, synthetic data: AC1 test_pb_last_data.test_1_failed_run on a real PocketBase, red on the 0.15.0 code (last data 82 minutes behind the newest batch), green on 0.16.0. AC2 test_last_data (last data from the 75 s pass; the hourly figures get a marker after 90 minutes; a stopped pass is said on the pages). AC3 test_pb_last_data.test_2_delete_day and test_3_delete_all, and test_frontend_last_data for the words on the pages, red before, green after. AC4 suite 768 OK, 3 skipped; 29 of 29 mutants red; 20 images before and 20 after; coordinator GO 02:54. Live: check at 10:51 and after the 11:27 run (OK, 191 s) CHECK OK, last data behind False, 22 of 23 active units at most 2 minutes old, pages without errors at 1280 and 375. NOT verified: a real phone; the words 'last data may be behind' on the live pages (the pass was never behind), and on Statistics in any browser.
<!-- SECTION:NOTES:END -->
