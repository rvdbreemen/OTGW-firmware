---
id: TASK-3982
title: >-
  tests: test_sat_push_after_return_3777 mock lacks hasOTCommandInterface (after
  2.0.2)
status: To Do
assignee: []
created_date: '2026-12-30 19:57'
updated_date: '2026-12-30T20:40:00Z'
labels:
  - tests
  - sat
milestone: 2.1.0
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found during the 2.0.2 soak test series (Claude-dev, 20:57): tests/test_sat_push_after_return_3777.py fails to build with 'hasOTCommandInterface: identifier not found'. Cause: TASK-3903 (75a53e353, 29 Dec) added that call to satTCPushOff() and the test's mock lacks it; a full copy of 2.0.1 gives the same error, so not from TASK-3945/3948; the firmware compiles. The behaviour this test guards (TASK-3777, resend the setpoint to the thermostat after dropout) was not checked by this test in 2.0.1 and 2.0.2. Repair after 2.0.2: one line of mock.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 test_sat_push_after_return_3777.py builds and passes on dev with the new hasOTCommandInterface mock; evaluate.py --quick green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 20:07 Claude-dev ran the restored test_sat_push_after_return_3777 on the production code (6f3481092): 51 checks, 50 green, 1 red: test_push_switched_off_during_the_loss_with_follow_on expects 1 TC command and counts 2; the second is the TC=0 TASK-3903 deliberately sends when Push setpoint is turned off. Removing only those lines makes it green; target and takeover are correct. The firmware does what TASK-3903 and the manual say; the test expectation is outdated. TASK-3982 repairs both: the missing mock and this expectation. Soak series 89 green, 1 red; no reason to hold 2.0.2.

2026-12-30 20:40 second red test in the soak test series: test_ot_override_refused_3033 (10 of 11 green; test_wiring red). Cause: test_wiring looks for an exact source line 'if (accepted) otOverrideNoteCommand(c.text, c.len);'; since 6c69102af (TASK-3904, 29-12 21:02) there is a block with braces because a second line came in (OTDirect.ino:4854-4855). The guarded behaviour still holds; the other 10 tests are green; the same code is in v2.0.1 (in v2.0.0 the old line was there). Repair only the test expectation in TASK-3982 after the freeze. Test series: 2 red, both outdated test expectations (3777 and 3033).
<!-- SECTION:NOTES:END -->
