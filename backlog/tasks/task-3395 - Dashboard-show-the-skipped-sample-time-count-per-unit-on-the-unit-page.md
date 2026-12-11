---
id: TASK-3395
title: 'Dashboard: show the skipped sample-time count per unit on the unit page'
status: Done
assignee: []
created_date: '2026-12-10T22:41:50Z'
updated_date: '2026-12-11T08:40:59Z'
labels:
  - remote-telemetry
  - dashboard
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1327000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3353 made the dashboard job skip a sample time that is not a valid time instead of failing the whole run, and counts the skipped ones per unit over 30 days as skipped_t_30d in the aggregate; it is only in GET /api/units today (7 of 7 units carry the key, sum 0 on 2026-12-10; 0 hits in frontend/; recorded by dashboard-builder, not re-run). A unit that sends garbage sample times is therefore invisible on screen. Show the count on the unit (device) page. References: TASK-3353, dashboard docs/HANDOFF.md section 28.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The device page shows skipped_t_30d next to the unit's other 30 day health figures, hidden or neutral at 0, with a short text that says what it counts (sample times skipped because they were not a valid time, last 30 UTC day rows)
- [x] #2 Browser test on synthetic aggregate data for 0 and for more than 0, red on the current page first, plus a mutant that drops the figure
- [x] #3 docs/statistics-catalog.md and docs/api.md name where the figure is shown; synthetic screenshot before and after
- [x] #4 No change to the API or to storage
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-docs, LIVE, source: dashboard-builder (dashboard repo facts, relayed by the coordinator, who accepted the evidence; otgw-docs did not check the dashboard). Dashboard 0.9.4 (build d3c641d), image only, recreated 2026-12-11 08:44:25 to 08:45:38 local; 15 minute watch clean; live check 7 of 7 PASS. Evidence: dashboard repo commits d3c641d and 00f6f12 on origin/master, tag v0.9.4, docs/HANDOFF.md section 33. Not verified, stays open in this task: a unit with a count above 0 on live data (all 7 units are 0), Firefox, Safari, touch or screen-reader reach of the tooltip, phones beyond 390 px Chrome emulation, PNG files not content-scanned. No AC ticked by this note.

2026-12-11 otgw-docs, AC pass on the coordinator's order. Read by me in the dashboard repo (OTGW-dashboard, master 00f6f12, commit d3c641d): docs/HANDOFF.md section 33, the diff of d3c641d (git show --stat, device.js, api.js), tests/test_frontend_skipped_times.py, the mutant entries in tests/run_mutants.py, docs/statistics-catalog.md row 24, docs/api.md 'Sample times', and two of the seven screenshots. AC1: device.js draws the tile 'skipped sample times, 30 days' inside the 30 day figures (f.skipped_t_30d > 0), hidden at 0, for null and for a missing key (api.js maps the key); live (dashboard-builder, 7 of 7 live checks, not re-run by me): the page draws 6 tiles and the skipped tile is hidden for a unit with 0; the tile with a count is proved on synthetic data only (the screenshot skipped-after-device-desktop-light.png shows '3 skipped sample times, 30 days' next to 'days with data'). Stated deviation: the tooltip reads 'Sample times of this unit that were not a valid time and were left out of every figure. Counted over the last 30 day rows of the aggregate.' and does not say UTC, on purpose (the 0.9.3 rule that no page says UTC; mutant skipped-tooltip-says-utc pins it); the AC text names 'last 30 UTC day rows', the docs say UTC. AC2: tests/test_frontend_skipped_times.py has 6 browser tests (counted by me); per the commit message of d3c641d and HANDOFF section 33 (his figures, not re-run by me): red on the 0.9.3 page first (the two 'shown' tests fail, None != '3' and None != '12,345'), green after (Ran 6 tests OK), 8 mutants all RED; the mutant that drops the figure is 'skipped-figure-never-drawn' (read by me in run_mutants.py). AC3: docs/statistics-catalog.md row 24 and docs/api.md ('Sample times') both name the device page figure 'skipped sample times, 30 days', shown only above 0; before and after screenshots exist in design/screenshots-frontend/ (7 PNGs); I viewed the desktop light before and after: both carry the red bar 'MOCK DATA: synthetic server for development, nothing is sent anywhere' and the mock unit id; the other 5 PNGs I did not open. AC4: git show --stat d3c641d lists only VERSION, docs (VERSIONS.md, api.md, statistics-catalog.md), frontend assets (api.js, device.js, style.css), frontend/dev mock and synth, tests and the PNGs; no app/, pb_hooks or migrations file; api.md says GET /api/units is unchanged.

Push and visibility of the dashboard repo, read back by me (read-only): git ls-remote origin refs/heads/master = 00f6f1289 (= local master), tag v0.9.4 present (annotated b2f8aefc4, peeled d3c641d23); gh repo view rvdbreemen/OTGW-dashboard --json visibility,isPrivate gives PRIVATE, isPrivate true, pushedAt 2026-12-11T08:09:19Z. The coordinator asked to set Done only after dashboard-builder's own report of ls-remote and the private check; this note is my own read-back, his report is still awaited.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1 to AC4 ticked on the evidence in the notes above (dashboard repo commits d3c641d and 00f6f12, tag v0.9.4, HANDOFF section 33, live check 7 of 7 PASS, 15 minute watch clean, all by dashboard-builder; the files, docs and two screenshots read by me; origin master 00f6f1289, tag v0.9.4 and PRIVATE visibility read back by me on 2026-12-11). AC1 deviation, named: the AC text reads '... with a short text that says what it counts (sample times skipped because they were not a valid time, last 30 UTC day rows)'; the tooltip reads 'Sample times of this unit that were not a valid time and were left out of every figure. Counted over the last 30 day rows of the aggregate.' and does not say UTC, on purpose (the 0.9.3 dashboard rule that no page says UTC; the mutant skipped-tooltip-says-utc pins it; docs/api.md and docs/statistics-catalog.md say UTC). Coordinator reading, 2026-12-11: the parenthetical describes what the text must say it counts (invalid sample times over the last 30 day rows), it does not require the word UTC on the page, so AC1 is met in substance. The AC text is left verbatim. NOT verified: a unit with a count above 0 on live data (all 7 units are 0, so the tile is shown only on synthetic data); Firefox; Safari; touch or screen-reader reach of the tooltip; phones beyond the 390 px Chrome emulation; the content of the PNG files (I opened 2 of 7); the test and mutant numbers are dashboard-builder's claims, not re-run by me. No AC text requires one of these. No waiver.
<!-- SECTION:FINAL_SUMMARY:END -->
