---
id: TASK-3919
title: >-
  PIC: the shown gateway mode follows a GW= command within seconds, not after
  one or two minutes
status: Done
assignee: []
created_date: '2026-12-27T19:08:55Z'
updated_date: '2026-12-29T22:17:47Z'
field_updated_at:
  status: '2026-12-29T22:17:30.211Z'
  content: '2026-12-29T22:17:47.254Z'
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
  - at: '2026-12-29T20:11:31Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 2, 5]}
  - at: '2026-12-29T20:32:54Z'
    checked: {ac: [3]}
  - at: '2026-12-29T22:17:30Z'
    from: In Progress
    status: Done
    checked: {ac: [4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On a gateway with a PIC the page, the API and MQTT keep the old gateway mode for one to two minutes after GW=0 or GW=1. SAT reads the same value, so for that time it also works with the old mode. Seen on an Original OTGW with 2.0.0-beta.1042+754da91: 70 s after GW=1 over REST the mode was still OFF, twice. Not new in RC5: the function is the same in RC4.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 After an accepted GW=0 or GW=1 over REST, MQTT or port 25238 the firmware asks the PIC for its mode (PR=M) once, and the new mode is shown within 10 seconds
- [x] #2 While a client is connected to port 25238 the firmware sends no other PR=M of its own than the one question of criterion 1 (TASK-3584)
- [x] #3 The question of every minute is no longer skipped because the round came a few milliseconds early
- [x] #4 A test fails on the old code and passes on the fix, and the time from GW= to the new mode is measured on an Original OTGW
- [x] #5 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Request of otgw-dev, 2026-12-27 19:22. Robert, interactive in the coordinator session, 2026-12-27T19:07:01Z: "Ja, taak 2.0.1 (Recommended)"; no work before 2.0.0. Criteria 4 and 5 and the exception in criterion 2 were added by otgw-docs. Without that exception criterion 1 and 2 contradict each other when a client is connected. The consequence is that such a client can see one PR: M answer it did not ask for; whether that is right is to be decided when the task is picked up.

Read in the code on lane/rc5, bdd835309: queryOTGWgatewaymode() (OTGW-Core.ino) refuses a question within 60000 ms of the last one, and is called once per 60 s from doTaskEvery60s(). According to otgw-dev that timer runs on a fixed schedule, so a round that comes slightly early is skipped and the wait can be about 120 s; not measured. With a client on port 25238 it does not ask at all once the mode is known. Evidence of the 70 s: OTGW-field-data/bench-63/1042/s6b.out; the second time a client was connected.

2026-12-29 otgw-docs: fix merged to dev 4c58e0204 (beta.1050; requestGatewayModeReadback after an accepted GW=0/1 echo; same guards as the periodic PR=M: no own PR=M with a port 25238 client, no duplicate, no readback without a PIC). Tests: test_pr_after_gw_3919.py 5/5 (test_reads_the_mode_at_once, test_no_extra_pr_m_with_a_port_25238_client, test_no_duplicate_when_pr_m_already_waits, test_no_readback_without_a_pic, test_check_command_response_hooks_gw_zero_or_one) + test_pr_polling_stream_guard 5/5; old red per dev-4; evaluate --quick 115/0. AC1, AC2, AC5 ticked (within 10 s follows from the immediate readback; the measured time is AC4). LEFT OPEN: AC3 (the minute question no longer skipped because the round came a few milliseconds early - not shown in the commit or tests), AC4 (time from GW= to the new mode measured on an Original OTGW - bench not done).

2026-12-29 otgw-docs: AC3 closed by dev-4 4dd81caa2 (beta.1052; fix(pic): allow the minute PR=M query a little early; test_pr_after_gw_3919 5/5 with the new cases). AC4 stays open: bench measurement of the time from GW= to the new mode on an Original OTGW. 4/5, In Progress.

2026-12-29 otgw-docs bench evidence: bench recheck PASS on .63 (Original OTGW): GW=0 2.18 s, GW=1 2.14 s from GW= to the new mode (well within 10 s); tests/test_pr_after_gw_3919.py 5/5 (test_reads_the_mode_at_once etc.). AC4 ticked.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done. Fix 4c58e0204 + 4dd81caa2 (requestGatewayModeReadback after accepted GW=0/1, minute PR=M early allowance); tests/test_pr_after_gw_3919.py 5/5; bench on .63: GW=0 2.18 s, GW=1 2.14 s; evaluate.py --quick Failed 0.
<!-- SECTION:FINAL_SUMMARY:END -->
