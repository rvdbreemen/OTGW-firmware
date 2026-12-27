---
id: TASK-3911
title: >-
  Review PR #752: clear the SAT setpoint mismatch timer after a confirmed PIC
  write of the current target (GH #751)
status: To Do
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-27T09:32:12Z'
labels:
  - github
  - pr
  - sat
dependencies: []
priority: high
ordinal: 3867000
workflow_history:
  - at: '2026-12-27T09:32:21Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GitHub issue #751 and pull request #752, both by dafik, against dev. Head read on 2026-12-27: 4b57b326f, on 329b43194.

The report: on an Original OTGW with PIC firmware 6.8, SAT in PWM showed setpoint_mismatch on beta.883, although the boiler had acknowledged the current setpoint several times in between. SAT compares every 30 s; when the target changes often, three checks in a row can each see a different value. A shorter run on RC3 did not show the warning.

The pull request: a gateway write of the current target (R, MsgID 1), followed within 500 ms by the Write-Ack of the boiler, clears the 60 s timer and the warning. According to the author the heating algorithm, the commands and the safety checks do not change. The author tested on the host and built it, but did not flash it or try it on a boiler.

https://github.com/rvdbreemen/OTGW-firmware/issues/751

https://github.com/rvdbreemen/OTGW-firmware/pull/752

Reviewer: otgw-dev-2. Whether it is merged, and in which release, is a decision of Robert.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The report is checked against the code of dev: the warning can appear while the boiler acknowledged the current target, shown by a host test that is red on the old code and green on the pull request
- [ ] #2 The review says with file:line whether the change touches anything else than the warning: heating control, commands, safety checks, MQTT, replay and the OTGW32 path
- [ ] #3 The tests and the build are green on the pull request rebased on dev, with python evaluate.py --quick without a new FAIL
- [ ] #4 The memory it costs is measured on the same base, static RAM and free heap (the author computes 128 B for the queue, which is made on the heap at start), and static RAM stays within the limit
- [ ] #5 Bench on an Original OTGW with an ESP32-S3 module: the warning does not appear while every write of the target is acknowledged, and still appears when the boiler does not get the target
- [ ] #6 Merged only after a yes of Robert for this pull request
<!-- AC:END -->
