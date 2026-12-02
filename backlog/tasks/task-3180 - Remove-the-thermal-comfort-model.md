---
id: TASK-3180
title: Remove the thermal comfort model
status: To Do
assignee:
  - '@otgw-docs'
created_date: '2026-12-02T05:39:00Z'
labels:
  - sat
milestone: 2.1.0
dependencies: []
ordinal: 1211000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert and Sergeant D: SAT uses the actual room temperature in every path (Sergeant D entry 515, 2026-11-28; entry 516 keeps the option in 2.0.0 as it is). For 2.1.0: remove the Thermal comfort option completely: the setting, its web UI and REST exposure and the humidity input for it, with a migration for a stored value. Replaces TASK-3048 (rejected, entry 515). What happens to the published index topics is open as Q-3048c (queued, not asked); Q-3048d (queued) asks to confirm that the measured room temperature is used in every path.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Setting, web UI, REST and the humidity input for the thermal comfort option are removed; a stored value migrates without error (the migration choice follows Q-3048c)
- [ ] #2 SAT uses the measured room temperature in every path (thermostat, Bluetooth sensor, external, averaged rooms, zones); humidity changes no control value; host test on the real code, red on the old code
- [ ] #3 Manual (en, nl), MQTT.md and REST docs updated; the fate of the index topics follows the answer to Q-3048c, recorded as a register entry before the change
<!-- AC:END -->
