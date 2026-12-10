---
id: TASK-3378
title: >-
  Dashboard shows every time in Amsterdam time (CET/CEST) and every per-day
  figure is an Amsterdam calendar day; storage and API stay UTC
status: In Progress
assignee: []
created_date: '2026-12-10T19:11:39Z'
updated_date: '2026-12-10T21:01:13Z'
labels:
  - remote-telemetry
  - dashboard
milestone: 2.0.0
dependencies: []
references:
  - Robert 10 Dec 20:02 dashboard time in UTC
priority: medium
ordinal: 1314000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-12-10 20:02 (relayed by the coordinator): the dashboard header said 'Updated 18:57 UTC' while his clock read 19:57, UTC reads as a one hour lag; times must be shown in Europe/Amsterdam (CET UTC+1 now, CEST UTC+2 in summer) for all dashboard functions. Inventory read in dashboard 0.9.1 (frontend/assets/*.js, *.html, server routes; no export, report or download route exists, only GET/POST /api/* and static files): every time reaches the browser as ISO Z or epoch ms and is rendered as UTC by A.hhmm/A.hms/A.ymd/A.dayLabel (toISOString) plus direct slices of ISO strings (guard history, map card, heatmap titles, liveness last seen, gaps and events titles, frames table). Chart x ticks are aligned to UTC multiples, so 2, 3, 6, 12 h ticks would read 01:00, 07:00 on the Amsterdam clock. Decision 2026-12-10 20:10 (coordinator): Phase A = display only (instants and hour buckets: whole-hour offsets, numbers identical), deploy first as 0.9.2. Phase C = day boundaries: the Device page 30-day strip, today star, Day and 72 h windows, flame bars per UTC hour and the 1 h / 5 min presets (start 19:00 UTC); the 7-full-UTC-day average and today so far (Home, Units, Statistics); Statistics Storage per day; Statistics Liveness; the job's per-day aggregates and the decode cache (keyed by UTC day). Phase C ships alone as its own release (0.9.3) after phase A, with a written plan to the coordinator before any deploy: Robert's DM answer 'C' (20:10, read by the coordinator as all days local, Europe/Amsterdam, not yet confirmed) asks for a local day everywhere; this task is phase A only, in phase A the day functions stay UTC days and the UI says so (one column is one UTC day, 01:00 to 01:00 CET). The delete-day rule (day = UTC unless dash_settings tz:<uid> or tz:default names a zone) is not touched. Retention is a rolling instant, not a day boundary.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Instants render in Europe/Amsterdam with the zone label from an explicit timeZone, never the browser zone: with the browser pinned to America/New_York the fixed instant 2026-12-10T18:57:00Z shows 'Updated 19:57 CET' and 2026-07-10T18:57:00Z shows 'Updated 20:57 CEST' on the header badge (UTC time in its title); tests red on 0.9.1 first, then green
- [x] #2 No wording that states an instant says UTC any more on Home, Units, Device and Statistics (guard banner, guard panel and history, map card, chart range, readouts, rollup note, frames table and header, Statistics tooltips, axes and Processing); a grep of UTC and slice( over frontend/assets and the html leaves only deliberate 'UTC day' statements; tests per page with the pinned zone
- [x] #3 Chart x ticks on the 2, 3, 6, 12 h and day steps sit on the Amsterdam clock, midnight labels the date, including a 72 h window across the 2026-10-25 DST change; red first
- [x] #4 Storage, API and server logs stay UTC (no Python change except the version); the day-boundary functions of phase C stay UTC days in this task and the UI says so, with the local span of the selected day; the list of phase C functions is in the notes, phase C is planned separately
- [x] #5 Mutants go RED: a hard-coded +1 h offset (fails the July instant), the timeZone option removed (fails under the pinned New York zone), the zone label dropped
- [x] #6 Full suite green; before and after screenshots on synthetic mock data in design/screenshots-frontend (the mock clock 23:50Z is 00:50 CET on the next date, expected); deployed as 0.9.2 on the NAS with backup, rollback to 770421a and URL checks; the not-verified list written down
- [ ] #7 Phase C (0.9.3): every per-day figure is an Amsterdam calendar day of 23, 24 or 25 hours: day strip, per-unit and fleet daily figures, storage chart, liveness squares, 7-day window, flame bars (one per local hour) and 'Delete this day'; one zone DASH_TZ (default Europe/Amsterdam), keys tz:<uid> and tz:default no longer read; no data migration; tests red on 0.9.2 first, then green
- [ ] #8 Three proofs red then green BEFORE the 0.9.3 deploy: (1) day_preview equals the strip column bounds for 2026-03-28, 03-29, 03-30, 10-24, 10-25, 10-26, 12-10 and 07-10; (2) the real delete route on the PocketBase harness at the edge instants of both clock-change days deletes exactly the strip day; (3) four mutants RED: delete on the UTC day, strip on the UTC day, zone default dropped, DST day fixed at 24 hours
- [ ] #9 One read-only shadow run on live data (aggregates only, 4 character ids): totals equal grouped by UTC day and by Amsterdam day, share of batches whose day label moves reported; stated as a regrouping check, not as proof of the 0.9.3 code
- [ ] #10 Deployed as 0.9.3 with backup, rollback to 7643e95, live check (version, day-preview bounds, strip, delete dialog window) made only after generated_at is later than the recreate, 15 minute watch, not-verified list written; HANDOFF and VERSIONS updated
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Phase A (display only) shipped as dashboard 0.9.2 (build 7643e95, tag v0.9.2), live 2026-12-10 21:22 local, image only, rollback 770421a (dashboard docs/HANDOFF.md section 31; docs/VERSIONS.md). Evidence per AC 1 to 6 (recorded numbers, NOT re-run in this session): #1 and #2 tests/test_frontend_local_time.py (browser pinned to America/New_York), red on 0.9.1 first (10 of 11 browser tests failed), green after; 2026-12-10T18:57Z shows 19:57 CET and 2026-07-10T18:57Z shows 20:57 CEST; test 30 guards that no page states an instant in UTC. #3 tests/test_tz.js, both 2026 clock changes, 23 h day, 72 h window across 2026-10-25; 8 of 12 node tests failed on the UTC stub first. #4 API, storage and logs unchanged; per-day figures stayed UTC days and the UI said so (device range 2026-12-10 01:00 CET to 2026-12-11 01:00 CET live). #5 five new mutants in tests/run_mutants.py, all RED. #6 full suite 307 tests OK, node 19 of 19 (commit 7643e95); before and after screenshots tz-before-*.png and tz-after-*.png in design/screenshots-frontend (synthetic mock data); deployed with backup _deploy_backup_20261210c, rollback command and URL checks in HANDOFF 31, real Chrome over the LAN: 0 clock times with a UTC suffix on 4 pages, 15 minute watch clean; not shown: a clock-change day live (next 2027-03-28), Firefox, Safari, phones.
Phase C (day boundaries) decided with the coordinator on 2026-12-10: every per-day figure becomes an Amsterdam calendar day (23, 24 or 25 hours), one zone DASH_TZ (default Europe/Amsterdam), the keys tz:<uid> and tz:default are no longer read, no data migration (the job regroups the hourly rows by local date on every run). Status: code, tests and docs committed locally in the dashboard repo as 7b47013 (docs row d9151ff), NOT deployed; AC #7 to #10 below. The strip counts a batch by its reception hour, the delete route by its batch time t0: two bases, documented in the delete dialog and in HANDOFF, not changed.
<!-- SECTION:NOTES:END -->
