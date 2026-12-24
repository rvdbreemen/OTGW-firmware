---
id: TASK-3786
title: >-
  SAT stays idle for up to 24.8 days when it is switched on after 25 to 49 days
  off without a restart
status: Done
assignee:
  - '@claude'
created_date: '2026-12-23T23:25:42Z'
updated_date: '2026-12-24T09:23:29Z'
field_updated_at:
  status: '2026-12-24T09:23:29.687Z'
  assignee: '2026-12-23T23:50:15.523Z'
  content: '2026-12-24T09:23:29.687Z'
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
  - at: '2026-12-24T09:23:28Z'
    checked: {ac: [1, 2, 3, 4]}
  - at: '2026-12-24T09:23:29Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
DUE() in safeTimers.h compares through a signed 32-bit difference, which is right only when a timer is looked at at least every 24.8 days. With SAT off satControlLoopRun() returns before DUE(timerSATControl) (SATcontrol.ino:9014 at eb5d05b31), and switching SAT on does not restart that timer (settingStuff.ino:1321 and further; the restart at SATcontrol.ino:4909 happens once per boot). Calculated first control tick after switching on: 24.7 days after 25 days off, 19.7 after 30, 9.7 after 40; normal up to 24.8 days and at 50 days. Until then SAT is on in the settings but does not control. A restart of the gateway ends it. Found by reading; no field report known. Analysis: OTGW-field-data/_comms/timers-static-ram-20261224/judgement.md. Robert, interactive in the otgw-heap session, read back 2026-12-24 00:13: chose "Vóór stable, na RC3 (Recommended)".

The same kind of fault in hand-written time checks is repaired in this task as well (found by a complete search of the source and by a second reader on 2026-12-24):
1. SATcontrol.ino, satUpdatePvBoost(): the end of the 30 minute cooldown was compared as an absolute millis() value. The rule stays 30 minutes; only the comparison changes.
2. SATcontrol.ino, satCsNotDeliveredDecide(): after 24.8 days of unbroken watching the status said that the control setpoint does not reach the boiler, although it did. Status only.
3. RemoteTelemetryDevice.h, remoteTelemetryTask(): after 25 to 49 days without a network or without a valid clock the uploads could stay paused up to 24.8 days more. The waits of ADR-353 do not change.
4. SATcontrol.ino, satFrostGuardService(): a running frost guard paused for 60 s each time millis() starts again (every 49.7 days), because millis() was used as the time since boot. The 60 s after a real boot stay.
5. SATcontrol.ino and SATpm25Poll.h, the PM=25 and PM=28 polls: a reply or a fault of weeks ago counted as the answer to a new request, and the asking could stop when millis() starts again.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host test on the real __Due__() and the real SAT switch-on path: SAT off for 24, 25, 30, 40 and 50 days, then on, gives the first control tick within one control interval; red on the old code for 25, 30 and 40 days, green on the fix
- [x] #2 Every other timer that can go unread for more than 24.8 days is listed with what the user would notice, and is covered by the fix or named as accepted
- [x] #3 Normal timer behaviour is unchanged: the existing timer and SAT host tests pass, including the MQTT retry times and the start offset of the 5 minute timer
- [x] #4 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Failing host tests on the real code: the SAT path (test_sat_switch_on_after_long_off.py) and the three comparisons (test_timers_unread_for_weeks.py). 2. __Due__() in safeTimers.h: a due time further ahead than interval + 60 s has passed; no signed arithmetic. 3. The same rule in the two hand-written comparisons with the same fault: isDripDeferred() in MQTTstuff.ino and satHeartbeatDue() in SATmqttPublish.cpp. 4. The existing tests that use these files. 5. One build and one bench run together with TASK-3787.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive, read back 2026-12-24 about 00:33: chose "In RC3 (Recommended)". This replaces the choice of 00:13 in the description (before stable, after RC3).

2026-12-24, otgw-heap. The change now covers more than __Due__(): the discovery cooldown, the repeat of the SAT topics, the PV boost cooldown, the PM=25 and PM=28 counters, the check that CS reaches the boiler and the login of the remote telemetry had the same signed 32-bit difference. The frost guard and the quiet time of MsgID 25 use the boot clock, which does not start again at 0 after 49.7 days. Robert typed here on 2026-12-24 01:14: "Repareer ook de vorstbeveiliging en de PM=25/PM=28-telling". No SAT rule changes: the PV boost cooldown stays 30 minutes and the frost guard waits 60 s after a boot.

Host tests, old code d3835bb90 (beta.787) red, 03:52 to 03:54: test_sat_switch_on_after_long_off.py no control tick in 10 minutes after 25, 30, 40, 49 and 75 days off (24 and 50 days pass); test_timers_unread_for_weeks.py 4 of 9 red; test_sat_frost_pm_after_weeks_3786.py 6 of 7 red; test_weeks_between_two_looks_3786.py 6 of 7 red. With the change all 25 tests are green.

AC2, timers that can still go unread for weeks, accepted as minor: the start gate of the weather read (SATweather.ino), the weather wizard (restAPI.ino), and the setpoint warning, which can drop 120 s after 49.7 days. The random start offset of ADR-353 rule 6 is not in the code and belongs to TASK-3516. Not verified: any run on a unit. The bench must show that the frost guard starts 60 s after a real boot and not earlier.

2026-12-24: put on top of TASK-3787 (d01f8eac7, beta.811) on the source of beta.807, because 807 stands at the static RAM limit. By reading, this change adds no static or state variable, so 0 B static RAM; the build must show it. Host tests around it: 54 files green on beta.787 (d3835bb90); 30 files green on this commit, among them the 17 that were left, the 4 tests of this task and the changed tests. evaluate.py --quick: 0 failed. Not run on it: test_sat_lowload_contract.py (30 minutes).

2026-12-24: the code is on dev since 08:41 (9366793ea, code of beta.813).

The extra places in the description rest on the words of Robert of 24 December: 00:28 "Los het timer issue goed op!!", 01:14 "Repareer ook de vorstbeveiliging en de PM=25/PM=28-telling" (both typed in the otgw-heap session) and 01:24 "Kan je dat punt van de telemetry upload nog oplossen?" (typed in the coordinator session).

2026-12-24, otgw-heap: test_sat_lowload_contract.py, called "not run" in an earlier note, did run on the landed code 55ce1c423: 35 tests, OK, 1 skipped (ledger 2.0.0-beta.813+55ce1c4, 07:54). AC3: the start offset in the criterion is the 30 to 60 s that the 5 minute timer gets at its first tick, and it is in the code; the random offset of ADR-353 rule 6 is another one and belongs to TASK-3516.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
SAT controls again at once when it is switched on after 25 to 49 days off, and the other timers with the same counting fault are repaired: the discovery cooldown, the repeat of the SAT topics on MQTT, the PV boost cooldown, the PM=25 and PM=28 counters, the check that CS reaches the boiler, the login of the remote telemetry and the frost guard. Public in 2.0.0-beta.813 (64cf3c4d9).

AC1: tests/test_sat_switch_on_after_long_off.py on the real __Due__() and the real switch-on path. Old code (d3835bb90): no control tick in 10 minutes after 25, 30, 40, 49 and 75 days off. With the change 2 of 2 green.
AC2: the list is in the notes. Accepted as minor: the start gate of the weather read, the weather wizard, and the setpoint warning, which can drop 120 s after 49.7 days.
AC3: test_timers_unread_for_weeks.py 9 of 9 (old and new rule equal in 3,000,000 random cases, with the MQTT retry times of 3 s and 42 s among them) and test_timer_macros_compile_time.py 2 of 2 (the start offset of the 5 minute timer); the timer and SAT tests in the notes are green.
AC4: evaluate.py --quick rc 0 on 55ce1c423, ledger 2.0.0-beta.813+55ce1c4, 06:52.
Run again on 2026-12-24: the four test files of this task, all green. Bench, normal case only (same ledger, 07:23 and 07:25): the first tick 0.13 s after SAT was switched on, and the frost guard starts as before after a restart.

Not verified: the case of weeks was only seen in host tests, never on a unit, and no test runs the MQTT connection code itself. No waiver. Related: TASK-3516 has the random offset of ADR-353.
<!-- SECTION:FINAL_SUMMARY:END -->
