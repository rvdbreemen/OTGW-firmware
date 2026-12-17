---
id: TASK-2942
title: >-
  Field check TASK-1803 AC1: OT= reaches the boiler through the thermostat's own
  MsgID 27
status: Done
assignee: []
created_date: '2026-11-20T01:27:00Z'
updated_date: '2026-12-17T09:39:21Z'
labels:
  - otdirect
  - field
milestone: 2.1.0
dependencies: []
ordinal: 1073000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-1803 AC1 (OT-Direct gateway mode, host-proven by tests/test_otd_relay_rw.py; .61 has no thermostat; tjfs's beta.161 captures have no OT= command). Needs a thermostat in OT-Direct gateway mode. Waived for 2.0.0 by Robert, Discord DM 1573146152524587149 ('A', reply to the coordinator's question 1573145337458065529): close the 2.0.0 task with a field waiver and one 2.1.0 follow-up per field AC.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 With a thermostat in gateway mode, OT= reaches the boiler through the thermostat's own MsgID 27 and the thermostat reads the OT= value (field capture)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: tests/test_otd_relay_rw.py exists; V: test file exists on origin/dev; task file titled Field-check, ACs unticked, waiver DM 1573146152524587149. Reason for In Review: Host-proven code merged; AC needs thermostat in gateway mode. Remaining: Field capture. Per Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom."

Waiver AC1 (Robert, interactive 09:37): "Reden is, als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Analyseer elke openstaande taak via deze regel, en zorg dat taken in progress en review hier mee afgestreept worden als dat nodig is. Verder Rond je taken af. Bench test = Host test." for "With a thermostat in gateway mode, OT= reaches the boiler through the thermostat's own MsgID 27 and the thermostat reads the OT= value (field capture)"

2026-12-17 (otgw-architect): closed under Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): Real-code relay test red on old (AC1 fails), green now; in beta.323.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (landed code, published beta, bench test = host test). Code dcc9d0462, first published beta v2.0.0-beta.323. Host tests run this session by the otgw-architect analysis: tests/test_otd_relay_rw.py: OK (red on old: shown: OTGW_OTD_INO = OTDirect.ino from dcc9d0462^ -> FAIL test_ac1_ot_rides_on_every_thermostat_read_27 and test_ac2_sw_sh_rewrite_the_next_read_once). Open ACs: AC1 waived (bench/field, host test is the substitute). NOT shown: Caveat: no real thermostat capture; PIC behaviour is from the asm read (gateway.asm :3071-3088). 234c1b470 (TASK-1751, beta.360) later touched the same test; green at HEAD. Follow-up: none. Analysis table: OTGW-field-data/_comms/rule_field_proves_code_2026-12-17.md.
<!-- SECTION:FINAL_SUMMARY:END -->
