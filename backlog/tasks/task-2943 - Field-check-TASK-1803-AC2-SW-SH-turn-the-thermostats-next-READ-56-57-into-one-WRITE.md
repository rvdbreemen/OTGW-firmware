---
id: TASK-2943
title: >-
  Field check TASK-1803 AC2: SW=/SH= turn the thermostat's next READ 56/57 into
  one WRITE
status: Done
assignee: []
created_date: '2026-11-20T01:28:00Z'
updated_date: '2026-12-17T09:39:28Z'
labels:
  - otdirect
  - field
milestone: 2.1.0
dependencies: []
ordinal: 1074000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-1803 AC2 (OT-Direct gateway mode, host-proven by tests/test_otd_relay_rw.py). Needs a thermostat in OT-Direct gateway mode. Waived for 2.0.0 by Robert, Discord DM 1573146152524587149 ('A', reply to the coordinator's question 1573145337458065529): close the 2.0.0 task with a field waiver and one 2.1.0 follow-up per field AC.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 SW= and SH= turn the thermostat's next READ 56/57 into one WRITE, as the PIC (including its MsgID 6 permission gate) (field capture)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: tests/test_otd_relay_rw.py exists; V: test file exists on origin/dev; task file titled Field-check, ACs unticked, waiver DM 1573146152524587149. Reason for In Review: Host-proven code merged; AC needs thermostat reading 56/57. Remaining: Field capture. Per Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom."

2026-12-07 otgw-docs (pointer, no status or AC change): bench note 2026-12-07 in TASK-1803: real-thermostat + PIC 6.8 case still not established.

Waiver AC1 (Robert, interactive 09:37): "Reden is, als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Analyseer elke openstaande taak via deze regel, en zorg dat taken in progress en review hier mee afgestreept worden als dat nodig is. Verder Rond je taken af. Bench test = Host test." for "SW= and SH= turn the thermostat's next READ 56/57 into one WRITE, as the PIC (including its MsgID 6 permission gate) (field capture)"

2026-12-17 (otgw-architect): closed under Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): Real-code relay test (once-only rewrite and MsgID 6 gate) green; sw_sh case red on old; in beta.323.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (landed code, published beta, bench test = host test). Code dcc9d0462, first published beta v2.0.0-beta.323. Host tests run this session by the otgw-architect analysis: tests/test_otd_relay_rw.py: OK (red on old: shown: OTGW_OTD_INO = OTDirect.ino from dcc9d0462^ -> FAIL test_ac1_ot_rides_on_every_thermostat_read_27 and test_ac2_sw_sh_rewrite_the_next_read_once). Open ACs: AC1 waived (bench/field, host test is the substitute). NOT shown: Caveat: the MsgID 6 gate test is green on old code too, so only the rewrite case is proven red. The bench on 2026-12-07 could not show a real thermostat READ 56/57 turned into one WRITE. Follow-up: none. Analysis table: OTGW-field-data/_comms/rule_field_proves_code_2026-12-17.md.
<!-- SECTION:FINAL_SUMMARY:END -->
