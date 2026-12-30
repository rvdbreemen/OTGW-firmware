---
id: TASK-3982
title: >-
  tests: test_sat_push_after_return_3777 mock lacks hasOTCommandInterface (after
  2.0.2)
status: To Do
assignee: []
created_date: '2026-12-30 19:57'
updated_date: '2026-12-30T19:57:00Z'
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
