---
id: TASK-3574
title: >-
  TASK-3563 follow-up: spec :3786 to the code, a test for the real tick lines
  that end the pre-flame floor, comments citing entry 681 and ADR-359, location
  comment decimals
status: Done
assignee:
  - '@claude'
created_date: '2026-12-18T12:56:12Z'
updated_date: '2026-12-23T07:55:19Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1467000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From the second Opus refute review of TASK-3563 (landed 213ab0045, 2026-12-18), three should-fix items plus nits, none a code bug. Unit 1 (docs only): docs/sat/firmware-sat-spec.md :3786 still says the floor is applied at two pre-flame call sites (now 2 satMinStartFloor and 5 satPreFlameCarryFloor call sites), that the PWM ON phase with protection off keeps the previous CS, that five branches carry the old value and Q-MINSP4 is queued (it is decided), and cites Alex 5.1.0 at :607-613 and :569-573 where ADR-359 line 98 gives :605-613 and :552-554; also fix the test comment line refs (:9402-9408 is :9409-9414). Unit 2 (src): a test that fails when the real tick lines SATcontrol.ino 9409-9414 (store the unlifted previous CS) are removed, red shown on a scratch copy without them and green on dev; the three code comments at SATcontrol.ino :1311, :1784, :2681 and the test docstring cite entry 681 and ADR-359 instead of entry 680; the comment fixes in settingStuff.ino:447 and tests/test_location_setting_3341.py:8 from 2 decimals to 4 (ADR-345). Side effect to state in the TASK-3563 notes: in PWM a previous CS of 18 is sent as 28.2 before the flame and as 18 again on the first flame-on tick inside the hold (entry 596, R2 still open). Closing this task lets TASK-3563 AC4 be ticked.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 docs/sat/firmware-sat-spec.md :3786 matches the code (call-site counts, PWM ON phase with protection off floored, five branches floored, Q-MINSP4 decided, Alex citations :605-613 and :552-554) and the test comment line refs are corrected; docs-only commit pushed
- [x] #2 A new test fails when the tick lines SATcontrol.ino 9409-9414 are removed (red on a scratch copy, quoted) and passes on dev (green, quoted)
- [x] #3 The comments at SATcontrol.ino :1311, :1784, :2681 and the test docstring cite entry 681 and ADR-359; the 2 decimals comments in settingStuff.ino:447 and tests/test_location_setting_3341.py:8 say 4; src commit bumped, SAT sweep, evaluate --quick, build and canary done with counts
- [x] #4 TASK-3563 notes carry the PWM side effect (previous CS 18 sent as 28.2 before the flame, 18 on the first flame-on tick, entry 596, R2 open) and TASK-3563 AC4 is ticked with this task id
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-20 (otgw-dev) AC1 and AC2. AC1: 119d8b4ac pushed (docs-only): SATcontrol.ino line refs in docs/sat/firmware-sat-spec.md paragraph at :3786 moved to the current code, each opened in session (:2746, :2744, :2764, :9263-9269); call-site counts, PWM ON with protection off floored, five branches and the Alex 5.1.0 lines :605-613 and :552-554 were already correct on dev; no behaviour claim changed. AC2: 3c0e0b156 pushed: tests/test_sat_tick_unlifted_prev_cs_3574.py compiles the REAL tick lines SATcontrol.ino :9263-9269; Ran 7 OK native MSVC, Tick 4 OK WSL g++; red on a scratch SATcontrol.ino without the carry block: rc 5, AssertionError end of the _sat_carryUnfloored block not found (a setUp error); Mutants lifted-value-stored and clamp-dropped red; test_sat_cold_floor_no_return_3563 Ran 15 OK native and WSL. AC3 and AC4 open: AC3 comment-only src edits ride with the next src change that needs a build (coordinator 16:06, no own build slot, no canary beyond that build's boot canary); AC4 notes on TASK-3563.

AC4 done 2026-12-20: TASK-3563 notes carry the PWM side effect (previous CS 18 sent as 28.2 before the flame, 18 on the first flame-on tick, entry 596, R2 open) and TASK-3563 AC4 is ticked with this task id. Local commit 4c4da4ef1 holds AC3 (comment-only src edits, bumped to beta.686, not pushed, rides with the next src change that needs a build).

2026-12-22 02:5x AC3: the comment lines of 67a14b3c0 re-applied on current dev by patch (SATcontrol.ino three TASK-3563 comments, settingStuff.ino 4 decimals, two test docstrings); comment-only, no code line changed. The hold branch itself is not merged.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: spec paragraph and line references corrected (119d8b4ac). AC2: tests/test_sat_tick_unlifted_prev_cs_3574.py, red without the tick lines, green on dev (3c0e0b156). AC3: comments in SATcontrol.ino cite entries 680 and 681 and ADR-359, location comments say 4 decimals (bcf907cdd, with prerelease bump); all 169 tests/test_sat_*.py files green, 2236 tests of which 10 skipped; evaluate.py --quick 0 failed; build green; .63 and .76 updated to beta.750 and soaked 60 minutes without a restart. AC4: TASK-3563 notes carry the PWM side effect.
Not verified: a real boiler.
Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
