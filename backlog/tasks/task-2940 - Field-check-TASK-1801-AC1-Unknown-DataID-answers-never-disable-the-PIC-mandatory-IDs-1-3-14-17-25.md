---
id: TASK-2940
title: >-
  Field check TASK-1801 AC1: Unknown-DataID answers never disable the
  PIC-mandatory IDs 1/3/14/17/25
status: Done
assignee: []
created_date: '2026-11-20T01:25:00Z'
updated_date: '2026-12-17T09:39:07Z'
labels:
  - otdirect
  - field
milestone: 2.1.0
dependencies: []
ordinal: 1071000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-1801 AC1 (OT-Direct, host-proven by tests/test_otd_mandatory_ids.py 5/5, red 3 on the old code; shipped beta.293). Needs a boiler that answers Unknown-DataID to 1/3/14/17/25. Waived for 2.0.0 by Robert, Discord DM 1573146152524587149 ('A', reply to the coordinator's question 1573145337458065529): close the 2.0.0 task with a field waiver and one 2.1.0 follow-up per field AC.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Unknown-DataID answers to 1, 3, 14, 17 and 25 never disable these IDs or turn them into alternative slots, as the PIC's MandatoryID (field capture on OT-Direct with a boiler that answers Unknown-DataID to one of them)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: tests/test_otd_mandatory_ids.py exists; V: test file exists on origin/dev; task file titled Field-check, ACs unticked, waiver DM 1573146152524587149. Reason for In Review: Host-proven code merged; AC needs a boiler answering Unknown-DataID. Remaining: Field capture. Per Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom."

Waiver AC1 (Robert, interactive 09:37): "Reden is, als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Analyseer elke openstaande taak via deze regel, en zorg dat taken in progress en review hier mee afgestreept worden als dat nodig is. Verder Rond je taken af. Bench test = Host test." for "Unknown-DataID answers to 1, 3, 14, 17 and 25 never disable these IDs or turn them into alternative slots, as the PIC's MandatoryID (field capture on OT-Direct with a boiler that answers Unknown-DataID to one of them)"

2026-12-17 (otgw-architect): closed under Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): Field-check of host-proven code; real-code test red on old (4 fail), green now; in beta.294.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (landed code, published beta, bench test = host test). Code 2444db273, first published beta v2.0.0-beta.294. Host tests run this session by the otgw-architect analysis: tests/test_otd_mandatory_ids.py: OK (red on old: shown: OTGW_OTD_INO = OTDirect.ino from 2444db273^ -> FAIL x4 (a data-invalid resets strikes, success enables struck entry, UI mark not alt slot, mand). Open ACs: AC1 waived (bench/field, host test is the substitute). NOT shown: Caveat: PIC ground truth is the asm read, no boiler that answers Unknown-DataID was captured. e2393ff4e (beta.339, PIC parity) later touched the same test; it still passes at HEAD. Follow-up: none. Analysis table: OTGW-field-data/_comms/rule_field_proves_code_2026-12-17.md.
<!-- SECTION:FINAL_SUMMARY:END -->
