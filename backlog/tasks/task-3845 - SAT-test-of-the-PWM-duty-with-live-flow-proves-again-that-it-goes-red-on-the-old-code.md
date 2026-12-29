---
id: TASK-3845
title: >-
  SAT test of the PWM duty with live flow proves again that it goes red on the
  old code
status: Done
assignee: []
created_date: '2026-12-25T06:42:33Z'
updated_date: '2026-12-29T20:32:51Z'
field_updated_at:
  content: '2026-12-29T20:32:51.098Z'
  status: '2026-12-29T20:32:51.097Z'
labels:
  - sat
  - tests
milestone: 2.0.1
dependencies: []
references:
  - TASK-2993
priority: low
ordinal: 3801000
workflow_history:
  - at: '2026-12-25T06:42:35Z'
    status: To Do
  - at: '2026-12-29T20:32:51Z'
    from: To Do
    status: Done
    checked: {ac: [1, 2]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
tests/test_sat_pwm_live_flow_duty_2993.py builds the real PWM code twice: the current code and the code from before TASK-2993 and TASK-2992. The old side does not compile with the shared harness of today, and the test then skips two checks: test_old_code_reproduces_the_logged_duty and test_old_code_was_at_range_5. The other 15 of 17 checks run and pass. So the proof that the replay goes red on the old behaviour is gone, and the run still ends with OK.

The comment in the file names the reason: cold-cutoff stubs that the shared harness no longer has. The compiler output was not read.

Robert, interactive, 2026-12-25 02:02: "Repareren (Recommended)", with the option text "De test wordt zo aangepast dat hij aantoonbaar rood wordt bij een fout. Kost wat werk, de firmware verandert niet." The release, interactive, about 07:43: "2.0.0 (Recommended)".

Advice of the SAT session: use a mutant of the current code, because that does not break each time the harness changes. Only one test file changes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The old side builds again, or a mutant of the current code (the EMA held for 180 s instead of 30 s) takes its place, and the replay goes red on it
- [x] #2 When the old side or the mutant does not build, the test fails. It does not skip
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst".

2026-12-29 otgw-docs: test change merged to dev b169f48e6 (test(sat): replace old-side skip with a 180 s EMA mutant, TASK-3845): tests/test_sat_pwm_live_flow_duty_2993.py uses a mutant of the current code (EMA held for 180 s instead of 30 s) and the replay goes red on it; when the mutant does not build the test fails instead of skipping. AC1 and AC2 ticked.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done 2026-12-29: b169f48e6 replaces the old-side skip with a 180 s EMA mutant; the replay goes red on the mutant and a non-building mutant fails the test (no skip). Test-only, no firmware change.
<!-- SECTION:FINAL_SUMMARY:END -->
