---
id: TASK-3951
title: >-
  Home Assistant thermostat card shows mode/action Off in master mode without a
  thermostat while SAT is active (GH #755)
status: To Do
assignee: []
created_date: '2026-12-30 12:17'
updated_date: '2026-12-30T12:21:00Z'
labels:
  - bug
  - sat
  - mqtt
milestone: m-4
dependencies: []
references:
  - 'https://github.com/rvdbreemen/OTGW-firmware/issues/755'
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Crash-Evans report on v2.0.1+758d44b (BlueFlame acknowledged with comment 8220278700). GH #755: in master mode without a thermostat, with SAT active, the Home Assistant thermostat card shows mode and action Off; the target and room temperature are correct. Not new in 2.0.1. Hypothesis: publishHvacMode() and publishHvacAction() in OTGW-Core.ino report off when bThermostatState is false; proposal: mode from SAT and action from the boiler status. Related: Done TASK-1979. Source: https://github.com/rvdbreemen/OTGW-firmware/issues/755
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Home Assistant mode follows SAT when SAT is active, not Off when no thermostat is attached.
- [ ] #2 Home Assistant action follows the boiler status (as TASK-1979 does) when there is no thermostat.
- [ ] #3 A test or code check proves the old behaviour is off and the fix reports the SAT mode; evaluate.py --quick green.
<!-- AC:END -->
