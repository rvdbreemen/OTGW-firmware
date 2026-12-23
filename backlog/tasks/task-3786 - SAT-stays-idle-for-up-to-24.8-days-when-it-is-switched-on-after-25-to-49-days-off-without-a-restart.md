---
id: TASK-3786
title: >-
  SAT stays idle for up to 24.8 days when it is switched on after 25 to 49 days
  off without a restart
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T23:25:42Z'
updated_date: '2026-12-23T23:50:15Z'
field_updated_at:
  status: '2026-12-23T23:50:15.523Z'
  assignee: '2026-12-23T23:50:15.523Z'
  content: '2026-12-23T23:50:15.523Z'
labels:
  - sat
  - bug
  - timers
milestone: 2.0.0
dependencies: []
priority: high
type: bug
ordinal: 3742000
workflow_history:
  - at: '2026-12-23T23:27:49Z'
    status: To Do
  - at: '2026-12-23T23:50:15Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
DUE() in safeTimers.h compares through a signed 32-bit difference, which is right only when a timer is looked at at least every 24.8 days. With SAT off satControlLoopRun() returns before DUE(timerSATControl) (SATcontrol.ino:9014 at eb5d05b31), and switching SAT on does not restart that timer (settingStuff.ino:1321 and further; the restart at SATcontrol.ino:4909 happens once per boot). Calculated first control tick after switching on: 24.7 days after 25 days off, 19.7 after 30, 9.7 after 40; normal up to 24.8 days and at 50 days. Until then SAT is on in the settings but does not control. A restart of the gateway ends it. Found by reading; no field report known. Analysis: OTGW-field-data/_comms/timers-static-ram-20261224/judgement.md. Robert, interactive in the otgw-heap session, read back 2026-12-24 00:13: chose "Vóór stable, na RC3 (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test on the real __Due__() and the real SAT switch-on path: SAT off for 24, 25, 30, 40 and 50 days, then on, gives the first control tick within one control interval; red on the old code for 25, 30 and 40 days, green on the fix
- [ ] #2 Every other timer that can go unread for more than 24.8 days is listed with what the user would notice, and is covered by the fix or named as accepted
- [ ] #3 Normal timer behaviour is unchanged: the existing timer and SAT host tests pass, including the MQTT retry times and the start offset of the 5 minute timer
- [ ] #4 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Failing host tests on the real code: the SAT path (test_sat_switch_on_after_long_off.py) and the three comparisons (test_timers_unread_for_weeks.py). 2. __Due__() in safeTimers.h: a due time further ahead than interval + 60 s has passed; no signed arithmetic. 3. The same rule in the two hand-written comparisons with the same fault: isDripDeferred() in MQTTstuff.ino and satHeartbeatDue() in SATmqttPublish.cpp. 4. The existing tests that use these files. 5. One build and one bench run together with TASK-3787.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive, read back 2026-12-24 about 00:33: chose "In RC3 (Recommended)". This replaces the choice of 00:13 in the description (before stable, after RC3).
<!-- SECTION:NOTES:END -->
