---
id: TASK-3900
title: >-
  SAT: switching SAT on with Push setpoint and Follow thermostat both on can
  keep SAT's old target
status: To Do
assignee:
  - '@otgw-dev'
created_date: '2026-12-26T19:19:42Z'
updated_date: '2026-12-26T22:07:00Z'
field_updated_at:
  assignee: '2026-12-26T19:24:17.018Z'
  content: '2026-12-26T22:07:00.750Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Register entry 614 says that the target becomes the setpoint of the thermostat every time SAT is switched on with Follow thermostat on. With Push setpoint also on, this often does not happen. After a pause longer than one control interval the control tick is due at once, because DUE(timerSATControl) (SATcontrol.ino:9273 in the lane of TASK-3777 on 41bb67910) stands behind the return for "SAT is off" in satControlLoopRun(). That tick sends TC= with SAT's old target before the first setpoint of the thermostat (MsgID 16) has come in. The thermostat takes the old target over, and SAT then adopts its own old value.

Who is affected: gateways with Push setpoint on (off by default). Follow thermostat switches on by itself the first time SAT is switched on with a thermostat present (entry 660). Found by otgw-dev while testing TASK-3777; it is older than that task. No user has reported it and it was not tried on a gateway.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 With Push setpoint and Follow thermostat on, SAT's target after switching SAT on is the thermostat's setpoint, when a thermostat is present that sends one. SAT's old target is not sent to it first
- [ ] #2 Without a thermostat setpoint (no thermostat, or one that never sends MsgID 16) Push setpoint still sends the target, after a wait with a named end
- [ ] #3 A host test is red on the old code and green on the fix, for at least four places in the rhythm of MsgID 16
- [ ] #4 python evaluate.py --quick shows no new FAIL and the SAT and Follow tests pass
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
<!-- SECTION:NOTES:END -->
