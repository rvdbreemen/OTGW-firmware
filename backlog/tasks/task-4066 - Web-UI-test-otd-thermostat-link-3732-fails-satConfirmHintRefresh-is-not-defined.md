---
id: TASK-4066
title: >-
  Web UI test otd-thermostat-link-3732 fails: satConfirmHintRefresh is not
  defined
status: In Progress
assignee:
  - '@claude-webui'
created_date: '2027-01-02T08:46:00Z'
updated_date: '2027-01-02T08:57:02Z'
field_updated_at:
  status: '2027-01-02T08:56:13.364Z'
  assignee: '2027-01-02T08:56:13.364Z'
  content: '2027-01-02T08:57:02.638Z'
labels:
  - webui
dependencies: []
priority: high
workflow_history:
  - at: '2027-01-02T08:56:13Z'
    from: To Do
    status: In Progress
  - at: '2027-01-02T08:57:02Z'
    checked: {ac: [1, 2]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-02 08:45: dev is red -- tests/webui/otd-thermostat-link-3732.test.mjs (11 tests) fails with 'satConfirmHintRefresh is not defined' since d34bfb45f (ADR-439 step 8): the test cuts functions out of v2.js and misses the new one. Repair the test (red/green). Owner @claude-webui; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 otd-thermostat-link-3732 is green on the page of dev
- [x] #2 The repaired test is still red on a page that shows the thermostat or boiler link wrongly
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 Claude-webui, lane/claude-4066 on dev 089beb363: the test cuts the link code out of v2.js and runs it. Since d34bfb45f that code also calls satConfirmHintRefresh(), which the test did not have. It gets an empty stand-in, next to the one for otdRunningRefresh(): the function only renews the hint of a settings row, which this test does not have. Test only; v2.js is unchanged and has the function, so no fault on the page was found.

Evidence, in OTGW-field-data/_evidence/task-4066: before 11 of 15 red, all 11 'satConfirmHintRefresh is not defined'; after 15 of 15 green. The repaired test on wrong pages: 12 red on v2.js from before TASK-3732 and 1 on the one from before TASK-3915; 10 red with the thermostat flag taken out of the page of dev and 1 with the boiler flag taken out. None of those is a 'not defined'. evaluate.py --quick 0 failed.

Not verified: no browser and no gateway, this test needs neither.
<!-- SECTION:NOTES:END -->
