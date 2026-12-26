---
id: TASK-3900
title: >-
  SAT: switching SAT on with Push setpoint and Follow thermostat both on can
  keep SAT's old target
status: To Do
assignee:
  - '@otgw-dev'
created_date: '2026-12-26T19:19:42Z'
updated_date: '2026-12-26T20:29:27Z'
field_updated_at:
  assignee: '2026-12-26T19:24:17.018Z'
  content: '2026-12-26T20:29:27.195Z'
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
<!-- SECTION:NOTES:END -->
