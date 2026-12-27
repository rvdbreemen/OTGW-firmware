---
id: TASK-3900
title: >-
  SAT: switching SAT on with Push setpoint and Follow thermostat both on can
  keep SAT's old target
status: In Review
assignee:
  - '@otgw-dev'
created_date: '2026-12-26T19:19:42Z'
updated_date: '2026-12-27T07:49:44Z'
field_updated_at:
  status: '2026-12-27T04:27:14.145Z'
  assignee: '2026-12-26T19:24:17.018Z'
  content: '2026-12-27T07:49:44.759Z'
labels:
  - sat
  - bug
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3856000
workflow_history:
  - at: '2026-12-26T19:19:46Z'
    status: To Do
  - at: '2026-12-27T04:27:14Z'
    from: To Do
    status: In Review
    checked: {ac: [1, 2, 3]}
  - at: '2026-12-27T07:49:44Z'
    checked: {ac: [4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Register entry 614 says that the target becomes the setpoint of the thermostat every time SAT is switched on with Follow thermostat on. With Push setpoint also on, this often does not happen. After a pause longer than one control interval the control tick is due at once, because DUE(timerSATControl) (SATcontrol.ino:9273 in the lane of TASK-3777 on 41bb67910) stands behind the return for "SAT is off" in satControlLoopRun(). That tick sends TC= with SAT's old target before the first setpoint of the thermostat (MsgID 16) has come in. The thermostat takes the old target over, and SAT then adopts its own old value.

Who is affected: gateways with Push setpoint on (off by default). Follow thermostat switches on by itself the first time SAT is switched on with a thermostat present (entry 660). Found by otgw-dev while testing TASK-3777; it is older than that task. No user has reported it and it was not tried on a gateway.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 With Push setpoint and Follow thermostat on, SAT's target after switching SAT on is the thermostat's setpoint, when a thermostat is present that sends one. SAT's old target is not sent to it first
- [x] #2 Without a thermostat setpoint (no thermostat, or one that never sends MsgID 16) Push setpoint still sends the target, after a wait with a named end
- [x] #3 A host test is red on the old code and green on the fix, for at least four places in the rhythm of MsgID 16
- [x] #4 python evaluate.py --quick shows no new FAIL and the SAT and Follow tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-26, before 20:17, passed on by the coordinator: "In 2.0.0 (Recommended)", only when it is ready on 27 December. The criteria are a proposal of otgw-dev.

Simulation by otgw-dev with the real functions of SATcontrol.ino and OTDirect.ino of 41bb67910, thermostat at 18.0, old target of SAT 21.0. Push off: 8 of 8 runs end at 18.0, no TC= sent. Push on, thermostat that takes the value over: 3 of 4 runs end at 21.0. Push on, thermostat that refuses: 4 of 4 end at 18.0, but in 3 of 4 the old target was sent. The control tick that is due at once is a model from reading the code. Files: OTGW-field-data/_comms/sat-switch-on-push/.

For otgw-dev, planned as beta.1009 (coordinator, 20:22).

The version number is beta.1011, not beta.1009 (coordinator, 20:53).

beta.1012 (note of otgw-dev, 2026-12-26). Cause. The control tick stands behind the "SAT is off" return of the control loop, so after a pause it is due at once (after a pause of more than 10 intervals, 5 minutes by default, one interval later: safeTimers.h). With Push setpoint and Follow thermostat both on it then sent TC= with SAT's old target before the first MsgID 16 of the thermostat. A thermostat that takes a TC= over reported that old target as its own setpoint, and Follow adopted it. The restart decision has a push of its own; on a gateway that started with SAT off it runs at the first switch-on and did the same.

What it does now. The setting calls satPushHoldAtSwitchOn() before it switches SAT on, because the control loop runs on another task. From then on SAT does not send its old target, not in the control tick and not in the restart decision, until the first usable MsgID 16 (5 to 30 C) of the thermostat is adopted. The wait ends 5 minutes after the switch-on: then SAT sends its own target. It comes once per switch-on: when that thermostat never reports a setpoint, later pushes (also the one of TASK-3777 after a loss) do not wait again. A hand-back during the wait (for example no flow temperature yet) does not end it. When Follow thermostat is off nothing changes.

Decisions. Register entries 611, 612, 614, 616, 617, 660 and 663. Robert 2026-12-26: "In 2.0.0 (Recommended)", when ready and tested on 27 December.

Limits. 1) A thermostat that connects, or writes its first MsgID 16, later than 5 minutes after the switch-on gets SAT's old target first; the longest time between two MsgID 16 frames in our recordings is 113 s. 2) A target that the user sets after the switch-on goes to the thermostat at the next control tick, as before this change; it does not wait. 3) A target that the user sets just before the switch-on is replaced by the setpoint of the thermostat (entry 614). 4) At a takeover after an MQTT loss, a TC= that is already in force keeps its own time stamp.

Evidence. tests/test_sat_switch_on_push_follow_3900.py compiles the real SATcontrol.ino, SATcycles.ino, SATpid.ino and the real SATenabled branch of updateSetting(), with a model of a thermostat. 17 tests green, with 13 wrong variants that must fail; on the code of beta.1011 the same test has 23 failures and no errors (4 tests need the change and are skipped). The thermostat writes its setpoint at 6 places in the rhythm, after a pause of 1 and of 7 minutes, with a thermostat that takes a pushed value over and one that does not. evaluate.py --quick: 114 checks passed, 1 warning (as before), 0 failed.

Not proven. A real thermostat on a gateway: no bench unit has one.

On origin/dev in cb46d74c6 (RC4, beta.1017), 2026-12-27. The bench ran on beta.1014+f07e579; the firmware of beta.1017 differs from it only in version, date, build number and checksums (build ledger of beta.1017+322dde9).

Evidence: tests/test_sat_switch_on_push_follow_3900.py, 17 of 17 green on f07e5796e. #1: test_the_target_becomes_the_setpoint_of_the_thermostat, test_switched_on_for_the_first_time_since_the_boot. #2: test_no_thermostat, test_a_thermostat_that_never_writes_its_setpoint, test_the_wait_comes_only_once; the wait ends after 5 minutes, once. #3: on the code of beta.1011 the same test has 23 failures and no errors (4 tests need the change and are skipped); the setpoint comes at 6 places in its rhythm.

Bench, a second OTGW32, 2026-12-27 00:01, beta.1014+f07e579, SAT simulation on, no boiler, no thermostat, 1 run: PASS. SAT switched on: `SATTC hold=20.0` after 0.1 s and `SATTC push=20.0` after 303.0 s, 300.2 s and 300.2 s (first time, after 60 s off, after 7 minutes off). A new target 1 minute after the switch-on goes out after 0.1 s. Follow off: push after 0.2 s, no wait. The same on RC3 (beta.999): push after 0.1 s, no hold.

Bench, an Original OTGW with an S3 module, 2026-12-27 00:13, the same build, SAT simulation on, no thermostat: PASS. Off for 60 s and off for 7 minutes: hold at the switch-on, push after 300.1 s both times. A new target goes out within 0.1 s. Follow off: push after 17.9 s, without the 5 minutes.

Bench evidence: OTGW-field-data/bench-unit2/rc4/, bench-63/1014/ and the ledger of beta.1014+f07e579. Not proven: taking over the setpoint of a real thermostat on a gateway; only the host test shows that.

#4 stays open: evaluate.py --quick shows no FAIL (115 passed), but four SAT test files were stopped by Windows Defender in the full round (test_sat_cs_delivery, test_sat_pid_semantics, test_sat_pressure_health, test_sat_lowload_contract). Whether their earlier green result counts is a question to Robert.

With Follow off the log still shows a line SATTC hold=, although nothing waits: updateSetting() clears the flag a few lines later. Only the text is wrong; repair it with the next change of this code.

Robert, interactive 08:47 on 2026-12-27, about the 5 test files that Windows Defender stops: "Ja, eerdere telt (Recommended)". So the earlier green result with the same compiled text counts for RC4; the comparison per file is in OTGW-field-data/_evidence/rc4-full/DEFENDER_BLOCKED.md. #4 ticked with that: test_sat_cs_delivery (17 tests, 1 skipped), test_sat_pid_semantics (28) and test_sat_pressure_health (9, 1 skipped) were green on 26 December on 9c2f2c368. test_sat_lowload_contract was green on 26 December at 22:55; the parts that Defender stops are the last two of the three files named before. The other SAT and Follow tests are green on f07e5796e, and evaluate.py --quick shows no FAIL (115 passed). These four files did not run on the code of beta.1014 or beta.1017 itself.
<!-- SECTION:NOTES:END -->
