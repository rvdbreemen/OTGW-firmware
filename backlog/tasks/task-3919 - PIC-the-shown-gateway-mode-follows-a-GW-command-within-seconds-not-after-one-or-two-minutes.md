---
id: TASK-3919
title: >-
  PIC: the shown gateway mode follows a GW= command within seconds, not after
  one or two minutes
status: To Do
assignee: []
created_date: '2026-12-27T19:08:55Z'
updated_date: '2026-12-27T19:09:04Z'
field_updated_at:
  content: '2026-12-27T19:09:04.798Z'
labels:
  - pic
  - bug
milestone: 2.0.1
dependencies: []
priority: low
ordinal: 3875000
workflow_history:
  - at: '2026-12-27T19:09:00Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On a gateway with a PIC the page, the API and MQTT keep the old gateway mode for one to two minutes after GW=0 or GW=1. SAT reads the same value, so for that time it also works with the old mode. Seen on an Original OTGW with 2.0.0-beta.1042+754da91: 70 s after GW=1 over REST the mode was still OFF, twice. Not new in RC5: the function is the same in RC4.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After an accepted GW=0 or GW=1 over REST, MQTT or port 25238 the firmware asks the PIC for its mode (PR=M) once, and the new mode is shown within 10 seconds
- [ ] #2 While a client is connected to port 25238 the firmware sends no other PR=M of its own than the one question of criterion 1 (TASK-3584)
- [ ] #3 The question of every minute is no longer skipped because the round came a few milliseconds early
- [ ] #4 A test fails on the old code and passes on the fix, and the time from GW= to the new mode is measured on an Original OTGW
- [ ] #5 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Request of otgw-dev, 2026-12-27 19:22. Robert, interactive in the coordinator session, 2026-12-27T19:07:01Z: "Ja, taak 2.0.1 (Recommended)"; no work before 2.0.0. Criteria 4 and 5 and the exception in criterion 2 were added by otgw-docs. Without that exception criterion 1 and 2 contradict each other when a client is connected. The consequence is that such a client can see one PR: M answer it did not ask for; whether that is right is to be decided when the task is picked up.

Read in the code on lane/rc5, bdd835309: queryOTGWgatewaymode() (OTGW-Core.ino) refuses a question within 60000 ms of the last one, and is called once per 60 s from doTaskEvery60s(). According to otgw-dev that timer runs on a fixed schedule, so a round that comes slightly early is skipped and the wait can be about 120 s; not measured. With a client on port 25238 it does not ask at all once the mode is known. Evidence of the 70 s: OTGW-field-data/bench-63/1042/s6b.out; the second time a client was connected.
<!-- SECTION:NOTES:END -->
