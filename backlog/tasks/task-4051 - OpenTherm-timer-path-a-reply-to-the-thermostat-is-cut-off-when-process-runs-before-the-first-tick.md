---
id: TASK-4051
title: >-
  OpenTherm timer path: a reply to the thermostat is cut off when process() runs
  before the first tick
status: To Do
assignee:
  - '@claude-dev-2'
created_date: '2027-01-01 21:56'
updated_date: '2027-01-01T21:57:00Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Claude-dev-2 2027-01-01 21:55 (via OMP-Coordinator): on the fallback path without an RMT channel, sendResponse() sets no start stamp before the first timer tick of 500 us. When process() runs in that time, the stamp is still that of the frame before, the stall check sees more than 10 ms and stops a healthy reply. Shown on the host with the real OpenTherm.cpp: process() after 100 and 400 us without a tick gives state IDLE and a stopped timer; with the tick first it is fine. Not measured on a unit. The normal OTGW32 build uses RMT, so only the fallback is affected. Evidence: OTGW-field-data/_evidence/task-4030/README.md and timer_path_check.py. Related to TASK-4030.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test is red on the old library and green on the repair, for a reply and for a request.
- [ ] #2 A timer that really stopped is still caught within 10 ms, shown by a test.
<!-- AC:END -->
