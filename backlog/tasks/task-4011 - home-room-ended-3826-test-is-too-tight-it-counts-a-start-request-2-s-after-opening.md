---
id: TASK-4011
title: >-
  home-room-ended-3826 test is too tight: it counts a start request 2 s after
  opening
status: Done
assignee:
  - '@claude-webui'
created_date: '2026-12-31T20:23:00Z'
updated_date: '2027-01-01T09:22:00Z'
labels:
  - test
milestone: 2.0.5
dependencies: []
priority: low
field_updated_at:
  status: '2027-01-01T09:05:42.164Z'
  content: '2027-01-01T09:05:52.468Z'
workflow_history:
  - at: '2027-01-01T09:05:42Z'
    from: To Do
    status: In Progress
  - at: '2027-01-01T09:05:52Z'
    checked: {ac: [1]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Chrome block 1 (6a531d989) 2026-12-31: home-room-ended-3826 went red once, then green 2x. Cause: the existing test counts the start request 2 s after opening; with counting 0.6 s later the dev page without the change is also 3/3 red. Not a 2.0.4 bug. Evidence: OTGW-field-data/_evidence/task-3992/ronde.log + meet-3826. Test only; milestone 2.0.5.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The test counts the start request at the right moment and is green on dev and unchanged pages.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 22:31 Claude-webui: cause, v2.js asks otmonitor once by itself 2 s after opening (setTimeout(fetchSeed, 2000)). The test counted from the moment that the first room temperature was shown, normally 0.5 to 0.8 s after opening. On a slow start the count was still running when that request came. Nothing else in the page asks otmonitor in this test: the socket stays open, there are live frames, no PS=1, and Monitor > Values is closed.

Change, test only: it waits for that request (15 s at most, with its own check), counts from there, and goes on for 0.5 s after the value went, so that an extra request of the same tick is seen too. Code read by OMP-webui: approved, not run.

NOT run yet: the test in Chrome, because the test slot belongs to the 302 host tests. AC1 stays open until then. The proof is ready in OTGW-field-data/_evidence/task-4011/bewijs.py: old test with a late count (must be red), new test with the same delay (green), new test on a page that does make an extra request (red), and three normal runs (green).

2026-12-31 22:42 Claude-webui: changed after the review of Claude-webui2, checked in v2.js. The 0.5 s of the note above was too short: otmonTick() runs every 2 s, first 2 to 4 s after the start, and sees the end only when an earlier tick saw the value. The test now waits 2.5 s before the clock jumps and counts 2.5 s after the value went, one whole tick on both sides. It also sends a keepalive right after the jump: the page closes a link that was silent for 90 s on its own clock (wsWatchdogTick), and then asks otmonitor. The test takes about 5 s longer.

bewijs.py now has ten runs, about 4 minutes: old test late (red), new test late (green), a page with an extra request 3 times (red), a page whose tick no longer draws Home again 2 times (red), the normal page 3 times (green). Still NOT run.

2027-01-01 10:01 Claude-webui: criterion 1 ticked: the test was 10 of 10 as expected on the old and the repaired version, on the page of dev and on unchanged pages (OTGW-field-data/_evidence/task-4011). Test only, no change to the page.

2027-01-01 09:21 Chrome combo run 2.0.5 stack 51/51 green, nothing skipped (36b9203a4; override-outside-sat-4018 6/6, statistics-overrides-4006 1/1, home-room-ended-3826 1/1, settings-load-failed-3822 12/12, override-home-3976 31/31).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Test now counts only after the request the page makes at the start; landed on dev in the 2.0.5 stack 36b9203a4. Chrome combo run 51/51 green (home-room-ended-3826 1/1). Not verified: build, real gateway.
<!-- SECTION:FINAL_SUMMARY:END -->
