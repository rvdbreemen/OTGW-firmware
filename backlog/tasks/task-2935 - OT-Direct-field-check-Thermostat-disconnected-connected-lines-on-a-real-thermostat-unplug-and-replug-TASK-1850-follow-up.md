---
id: TASK-2935
title: >-
  OT-Direct field check: Thermostat disconnected/connected lines on a real
  thermostat unplug and replug (TASK-1850 follow-up)
status: In Review
assignee: []
created_date: '2026-11-19T22:38:00Z'
updated_date: '2026-12-06T22:20:31Z'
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
<!-- SECTION:NOTES:END -->
