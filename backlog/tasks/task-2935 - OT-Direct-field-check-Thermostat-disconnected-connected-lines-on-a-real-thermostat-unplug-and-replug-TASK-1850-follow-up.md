---
id: TASK-2935
title: >-
  OT-Direct field check: Thermostat disconnected/connected lines on a real
  thermostat unplug and replug (TASK-1850 follow-up)
status: Done
assignee: []
created_date: '2026-11-19T22:38:00Z'
updated_date: '2026-12-17T09:39:00Z'
labels:
  - otdirect
  - parity
  - field
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1067000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-1850 (closed for 2.0.0 on host and bench evidence with a field waiver, Robert A, DM 1573103087613124832). OT-Direct has no thermostat simulation (loopback simulates the boiler only; otThermostatSeen is set only by real thermostat frames, OTDirect.ino:1301/2457), so the loss and return transitions were only proven by tests/test_otd_thermostat_lines.py on the real checkThermostatTimeout(). This task checks them on an OT-Direct unit with a real thermostat on its bus.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 On an OT-Direct unit with a real thermostat, unplugging it gives one Thermostat disconnected line on port 25238 and as an OTGW event after the setback timeout
- [ ] #2 Replugging it gives one Thermostat connected line on port 25238 and as an OTGW event, with and without an engaged setback
- [ ] #3 Evidence (port 25238 transcript and telnet or event log with timestamps) recorded in the task
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: tests/test_otd_thermostat_lines.py on origin/dev; parent TASK-1850 Done via 8eede4b50. AC is a real-thermostat unplug/replug capture. Commits: 8eede4b50. Reason for In Review: Host-proven code merged; remaining AC is field-only. Remaining: Field capture. Per Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom."

Waiver AC1 (Robert, interactive 09:37): "Reden is, als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Analyseer elke openstaande taak via deze regel, en zorg dat taken in progress en review hier mee afgestreept worden als dat nodig is. Verder Rond je taken af. Bench test = Host test." for "On an OT-Direct unit with a real thermostat, unplugging it gives one Thermostat disconnected line on port 25238 and as an OTGW event after the setback timeout"

Waiver AC2 (Robert, interactive 09:37): "Reden is, als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Analyseer elke openstaande taak via deze regel, en zorg dat taken in progress en review hier mee afgestreept worden als dat nodig is. Verder Rond je taken af. Bench test = Host test." for "Replugging it gives one Thermostat connected line on port 25238 and as an OTGW event, with and without an engaged setback"

Waiver AC3 (Robert, interactive 09:37): "Reden is, als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Analyseer elke openstaande taak via deze regel, en zorg dat taken in progress en review hier mee afgestreept worden als dat nodig is. Verder Rond je taken af. Bench test = Host test." for "Evidence (port 25238 transcript and telnet or event log with timestamps) recorded in the task"

2026-12-17 (otgw-architect): closed under Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): Real-function host test covers loss/return, setback on/off; red on old (5 fail), green now; code in beta.360.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (landed code, published beta, bench test = host test). Code 9b2a23287, first published beta v2.0.0-beta.360. Host tests run this session by the otgw-architect analysis: tests/test_otd_thermostat_lines.py: OK (red on old: shown: OTGW_OTD_REV=27309cb13^ python tests/test_otd_thermostat_lines.py -> 5 FAIL (loss, never-seen, return with/without setback, plugged-in-later), ). Open ACs: AC1 waived (bench/field, host test is the substitute); AC2 waived (bench/field, host test is the substitute); AC3 waived (bench/field, host test is the substitute). NOT shown: Caveat: what sets otThermostatSeen from real thermostat frames and the real bus are not covered (description says so). Follow-up: none. Analysis table: OTGW-field-data/_comms/rule_field_proves_code_2026-12-17.md.
<!-- SECTION:FINAL_SUMMARY:END -->
