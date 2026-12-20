---
id: TASK-3574
title: >-
  TASK-3563 follow-up: spec :3786 to the code, a test for the real tick lines
  that end the pre-flame floor, comments citing entry 681 and ADR-359, location
  comment decimals
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-18T12:56:12Z'
updated_date: '2026-12-20T14:56:20Z'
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
- [ ] #1 docs/sat/firmware-sat-spec.md :3786 matches the code (call-site counts, PWM ON phase with protection off floored, five branches floored, Q-MINSP4 decided, Alex citations :605-613 and :552-554) and the test comment line refs are corrected; docs-only commit pushed
- [ ] #2 A new test fails when the tick lines SATcontrol.ino 9409-9414 are removed (red on a scratch copy, quoted) and passes on dev (green, quoted)
- [ ] #3 The comments at SATcontrol.ino :1311, :1784, :2681 and the test docstring cite entry 681 and ADR-359; the 2 decimals comments in settingStuff.ino:447 and tests/test_location_setting_3341.py:8 say 4; src commit bumped, SAT sweep, evaluate --quick, build and canary done with counts
- [ ] #4 TASK-3563 notes carry the PWM side effect (previous CS 18 sent as 28.2 before the flame, 18 on the first flame-on tick, entry 596, R2 open) and TASK-3563 AC4 is ticked with this task id
<!-- AC:END -->
