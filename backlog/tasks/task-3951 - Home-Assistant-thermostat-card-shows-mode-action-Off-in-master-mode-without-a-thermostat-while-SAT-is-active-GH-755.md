---
id: TASK-3951
title: >-
  Home Assistant thermostat card shows mode/action Off in master mode without a
  thermostat while SAT is active (GH #755)
status: To Do
assignee: []
created_date: '2026-12-30 12:17'
updated_date: '2026-12-30T15:08:00Z'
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
- [ ] #1 The manual explains that the Home Assistant thermostat card shows Off without a thermostat, also with SAT on (ADR-156 unchanged), and that automations must use sat/active and centralheating topics instead.
- [ ] #2 GH #755 is closed with that explanation by BlueFlame, including that the Off comes from mode/action following the thermostat while the target and room temperatures on the card are correct.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 16:03 Robert chose interactively B (his words: 'B') on TASK-3951/GH #755: ADR-156 stays unchanged; the Home Assistant thermostat card stays Off when no thermostat is connected, also with SAT on. TASK-3951 becomes a docs/manual task: explain that the card shows Off without a thermostat and that automations must use the topic thermostat_connected (or hvac_mode); close GH #755 with that explanation (via BlueFlame after agreement). No firmware change.

2026-12-30 16:05: ACs set as a docs task. The architect's proposal applies: do not recommend hvac_mode/thermostat_connected, they come from the same bThermostatState; use sat/active and centralheating for automations. No firmware change.

2026-12-30 16:07 docs change by Claude-docs: the card stays Off (ADR-156); explain the card and that automations use sat/active and centralheating. Three MANUAL corrections that go with it: MANUAL.md line 1153 (presets/no mode choice), line 2122 (no 'switching heat off releases SAT control'), setpoint limits 5-30, and README line 206.
<!-- SECTION:NOTES:END -->
