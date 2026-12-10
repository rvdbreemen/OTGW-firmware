---
id: TASK-3378
title: >-
  Dashboard shows every time in UTC while the maintainer reads Amsterdam time:
  show instants in Europe/Amsterdam with CET/CEST, storage and API stay UTC, day
  boundaries stay UTC days until Robert decides
status: In Progress
assignee: []
created_date: '2026-12-10T19:11:39Z'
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
- [ ] #1 Instants render in Europe/Amsterdam with the zone label from an explicit timeZone, never the browser zone: with the browser pinned to America/New_York the fixed instant 2026-12-10T18:57:00Z shows 'Updated 19:57 CET' and 2026-07-10T18:57:00Z shows 'Updated 20:57 CEST' on the header badge (UTC time in its title); tests red on 0.9.1 first, then green
- [ ] #2 No wording that states an instant says UTC any more on Home, Units, Device and Statistics (guard banner, guard panel and history, map card, chart range, readouts, rollup note, frames table and header, Statistics tooltips, axes and Processing); a grep of UTC and slice( over frontend/assets and the html leaves only deliberate 'UTC day' statements; tests per page with the pinned zone
- [ ] #3 Chart x ticks on the 2, 3, 6, 12 h and day steps sit on the Amsterdam clock, midnight labels the date, including a 72 h window across the 2026-10-25 DST change; red first
- [ ] #4 Storage, API and server logs stay UTC (no Python change except the version); the day-boundary functions of phase C stay UTC days in this task and the UI says so, with the local span of the selected day; the list of phase C functions is in the notes, phase C is planned separately
- [ ] #5 Mutants go RED: a hard-coded +1 h offset (fails the July instant), the timeZone option removed (fails under the pinned New York zone), the zone label dropped
- [ ] #6 Full suite green; before and after screenshots on synthetic mock data in design/screenshots-frontend (the mock clock 23:50Z is 00:50 CET on the next date, expected); deployed as 0.9.2 on the NAS with backup, rollback to 770421a and URL checks; the not-verified list written down
<!-- AC:END -->
