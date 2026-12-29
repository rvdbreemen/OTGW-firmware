---
id: TASK-3903
title: 'SAT: send TC=0 once when Push setpoint is switched off while SAT keeps running'
status: Done
assignee: []
created_date: '2026-12-27T07:54:06Z'
updated_date: '2026-12-29T20:32:53Z'
field_updated_at:
  status: '2026-12-29T20:32:53.593Z'
  content: '2026-12-29T20:32:53.593Z'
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
  - at: '2026-12-29T20:14:50Z'
    checked: {ac: [5]}
  - at: '2026-12-29T20:32:53Z'
    from: In Progress
    status: Done
    checked: {ac: [2, 3]}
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
- [x] #2 When SAT had pushed nothing, nothing is sent. Switching SAT off after that sends no second TC=0. When TC=0 cannot be queued, it is tried again
- [x] #3 The notes say what happens with Follow thermostat on and with a thermostat that is reported lost at that moment, and a host test covers both
- [x] #4 Switching Push setpoint on again sends the present target, as before
- [x] #5 The manual (en and nl) says what happens when Push setpoint is switched off
- [x] #6 python evaluate.py --quick shows no new FAIL and the SAT tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: fix merged to dev 75a53e353 (beta.1051; Push setpoint off sends TC=0 once when _sat_tcPushed, clears _sat_tcPushed; addCommandToQueue TC=0 ...). Tests: tests/test_sat_push_setpoint.py 11/11 (test_o_push_off_sends_tc_zero_once: 100:TC=20.0; off1=TC=0; off2= ; test_e_push_off_on_resends: 100:TC=20.0; 130:TC=20.0); old red per dev-4; evaluate --quick 115/0. AC1, AC4, AC6 ticked. LEFT OPEN: AC2 (nothing pushed / second TC=0 after SAT off / TC=0 cannot be queued then retried - not each shown), AC3 (notes on Follow thermostat on and a thermostat reported lost + host test - no notes), AC5 (manual en and nl - the commit touches no docs).

2026-12-29 otgw-docs: AC5 manual update done on dev: docs/manuals/en/ch05-sat-thermostat.md (new paragraph after the TT=/TC= override section, line 680): "Switching Push setpoint off while SAT is on and SAT has pushed a TC= clears that override once: SAT sends TC=0 one time. If SAT has pushed nothing, nothing is sent, and switching SAT off after that sends no second TC=0 (TASK-3903)."; docs/manuals/nl/h05-sat-thermostaat.md (line 726): "Push setpoint uitzetten terwijl SAT aan staat en SAT een TC= heeft gepusht, heft die override eenmalig op: SAT stuurt één keer TC=0. Heeft SAT niets gepusht, dan wordt er niets gestuurd, en SAT daarna uitzetten stuurt geen tweede TC=0 (TASK-3903)."; docs/MANUAL.md regenerated with scripts/build_manual.py (6109 lines) and 'build_manual.py --check' matches. AC5 ticked; AC2 and AC3 stay open.

2026-12-29 otgw-docs: AC2 and AC3 closed by dev-4 338ec6b7c (tests/test_sat_push_setpoint.py: no-push, retry and stop paths for TC=0; Follow-setpoint-on and thermostat-reported-lost notes + host test). All 6 ACs ticked, Done.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done 2026-12-29: fix 75a53e353 (beta.1051) + tests 338ec6b7c; manual en/nl updated (AC5) on dev 68df689d6. AC1 TC=0 once, AC2 no-push/retry/stop, AC3 Follow/lost notes + test, AC4 push on resends, AC5 manual, AC6 evaluate 115/0 and SAT tests.
<!-- SECTION:FINAL_SUMMARY:END -->
