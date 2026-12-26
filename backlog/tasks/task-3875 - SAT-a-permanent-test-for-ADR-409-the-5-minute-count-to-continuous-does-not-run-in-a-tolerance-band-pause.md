---
id: TASK-3875
title: >-
  SAT: a permanent test for ADR-409, the 5 minute count to continuous does not
  run in a tolerance band pause
status: In Progress
assignee:
  - '@otgw-architect'
created_date: '2026-12-25T23:01:21Z'
updated_date: '2026-12-26T07:56:03Z'
field_updated_at:
  status: '2026-12-25T23:05:04.329Z'
  assignee: '2026-12-25T23:05:04.329Z'
  content: '2026-12-26T07:56:03.437Z'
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
  - at: '2026-12-26T07:56:03Z'
    checked: {ac: [1, 2, 3, 4, 5]}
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
- [x] #1 Host test on the real SAT control code, with PWM active, an off time of 0 and a tolerance band pause longer than 300 s: SAT stays in PWM during the whole pause
- [x] #2 After the pause SAT goes to continuous no earlier than 300 s after the last tick of the pause, and at most one control tick of 30 s later than that
- [x] #3 Without a pause the same input goes to continuous after 300 s, so the test does not pass because nothing happens
- [x] #4 The same test is red on a copy of the code in which a pause no longer resets the counts; the output of both runs is in the notes
- [x] #5 No file in src/ changes and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs, on the evidence of otgw-architect: the test is on dev in e390252db (tests/test_sat_tolerance_band.py, 25 lines, no file in src/). I read the tests, the script with the wrong copies and the raw output of the runs. The runs were made on dev 2a1e22fd4 plus the test; nothing under src/ changed between that commit and e390252db.

Run of 2026-12-26 08:34 to 08:36. Real code: 'Ran 33 tests', OK. Wrong copy 1, no call in the pause: 2 failures. Wrong copy 2, satCycleSkipAutoSwitch() does not reset the counts: the same 2 failures. In both: test_no_switch_to_continuous_during_a_band_pause ("('0', '1') != ('0', '2')", continuous where PWM is expected) and test_the_300s_to_continuous_start_again_after_a_band_pause ("330 not greater than or equal to 930"). python evaluate.py --quick at 08:49: 123 checks, 0 failed, 1 warning.

Per criterion: #1 the pause runs from tick 60 and SAT stays in PWM up to 1500 s. #2 the last tick of the pause is 630 s; continuous comes between 930 and 960 s. #3 test_saturated_pwm_without_a_pause_goes_to_continuous_after_300s: 330 s, 300 s after the first PWM tick. #4 the two red runs above. #5 the commit changes one test file. Not tested: a gateway or a real boiler; this is a host test on the real SAT source. The test records answer A of register entry 705; when that answer changes, the tests of #1 and #2 change too.
<!-- SECTION:NOTES:END -->
