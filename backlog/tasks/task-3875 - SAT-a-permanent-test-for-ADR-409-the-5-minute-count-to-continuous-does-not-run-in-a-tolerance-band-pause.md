---
id: TASK-3875
title: >-
  SAT: a permanent test for ADR-409, the 5 minute count to continuous does not
  run in a tolerance band pause
status: In Progress
assignee:
  - '@otgw-architect'
created_date: '2026-12-25T23:01:21Z'
updated_date: '2026-12-25T23:05:04Z'
field_updated_at:
  status: '2026-12-25T23:05:04.329Z'
  assignee: '2026-12-25T23:05:04.329Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
references:
  - ADR-409
priority: medium
ordinal: 3831000
workflow_history:
  - at: '2026-12-25T23:01:24Z'
    status: To Do
  - at: '2026-12-25T23:05:04Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-409 says that the 5 minute count from PWM to continuous does not run while a tolerance band pause holds heating off. The firmware already works this way, but no test in the repository holds it, so a later change could break it without notice.

Robert, interactive in the coordinator session, 2026-12-25, about 23:49, passed on by the coordinator: he chose "Vaste test ADR-409" in a list of new tasks. Tests only, no change in the firmware.

The base is the trial of otgw-architect, OTGW-field-data/_comms/pausecount_proef_2026-12-25.py, which runs the real control tick. The place for the test is tests/test_sat_tolerance_band.py, as ADR-409 says.

Points for the implementer:
- The trial compares the code with a copy that adds a condition. For the red case this test needs another copy: one without the call of satCycleSkipAutoSwitch() in a pause (SATcontrol.ino:9572-9576), or with the reset of the counts taken out of that function.
- The trial holds a fixed path to a worktree; the test must not.
- The count starts at the last control tick of the pause, so it can be full up to one tick (30 s) before heating has been allowed for 5 minutes (ADR-409, detail 1).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real SAT control code, with PWM active, an off time of 0 and a tolerance band pause longer than 300 s: SAT stays in PWM during the whole pause
- [ ] #2 After the pause SAT goes to continuous no earlier than 300 s after the last tick of the pause, and at most one control tick of 30 s later than that
- [ ] #3 Without a pause the same input goes to continuous after 300 s, so the test does not pass because nothing happens
- [ ] #4 The same test is red on a copy of the code in which a pause no longer resets the counts; the output of both runs is in the notes
- [ ] #5 No file in src/ changes and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->
