---
id: TASK-3903
title: 'SAT: send TC=0 once when Push setpoint is switched off while SAT keeps running'
status: In Progress
assignee: []
created_date: '2026-12-27T07:54:06Z'
updated_date: '2026-12-29T20:11:32Z'
field_updated_at:
  status: '2026-12-29T20:11:32.508Z'
  content: '2026-12-29T20:11:32.509Z'
labels:
  - firmware
  - sat
milestone: 2.0.1
dependencies: []
priority: medium
ordinal: 3859000
workflow_history:
  - at: '2026-12-27T07:54:11Z'
    status: To Do
  - at: '2026-12-29T20:11:32Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 4, 6]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
When the user switches "Push setpoint" off while SAT keeps running, the gateway sends nothing. The last setpoint that SAT pushed (TC=) then stays in force until the setpoint of the thermostat itself changes or SAT is switched off. Read in the code (SATcontrol.ino:983 and :9987: satTCPushOff() only clears the state of the last push; TC=0 goes out only from satSendRestore(), :927), not tested.

Wanted: SAT sends TC=0 once at that moment, as it does when it stops, so that the thermostat is free again. This is register entry 713 (SD-AUTO-20261227-01, question Q-PUSHOFF1): our own advice after 24 hours without a choice of Sergeant D. A later answer of Sergeant D wins, so check the register before the work starts.

Robert, interactive in the coordinator session, 2026-12-27, 08:50, asked which new tasks for 2.0.1 may be made: "TC=0 bij Push setpoint uit".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 When Push setpoint is switched off while SAT is on and SAT had pushed a setpoint, TC=0 is sent once. Host test on the real code, red on the old code and green on the fix, for the PIC board and for OT-Direct
- [ ] #2 When SAT had pushed nothing, nothing is sent. Switching SAT off after that sends no second TC=0. When TC=0 cannot be queued, it is tried again
- [ ] #3 The notes say what happens with Follow thermostat on and with a thermostat that is reported lost at that moment, and a host test covers both
- [x] #4 Switching Push setpoint on again sends the present target, as before
- [ ] #5 The manual (en and nl) says what happens when Push setpoint is switched off
- [x] #6 python evaluate.py --quick shows no new FAIL and the SAT tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: fix merged to dev 75a53e353 (beta.1051; Push setpoint off sends TC=0 once when _sat_tcPushed, clears _sat_tcPushed; addCommandToQueue TC=0 ...). Tests: tests/test_sat_push_setpoint.py 11/11 (test_o_push_off_sends_tc_zero_once: 100:TC=20.0; off1=TC=0; off2= ; test_e_push_off_on_resends: 100:TC=20.0; 130:TC=20.0); old red per dev-4; evaluate --quick 115/0. AC1, AC4, AC6 ticked. LEFT OPEN: AC2 (nothing pushed / second TC=0 after SAT off / TC=0 cannot be queued then retried - not each shown), AC3 (notes on Follow thermostat on and a thermostat reported lost + host test - no notes), AC5 (manual en and nl - the commit touches no docs).
<!-- SECTION:NOTES:END -->
