---
id: TASK-3951
title: >-
  Explain in the manual why the Home Assistant thermostat card shows Off without
  a thermostat while SAT is active (GH #755)
status: To Do
assignee: []
created_date: '2026-12-30 12:17'
updated_date: '2026-12-30T15:09:00Z'
labels:
  - sat
  - mqtt
  - docs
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
- [ ] #1 docs/MANUAL.md says that the card, hvac_mode and hvac_action stay off without a thermostat, also while SAT is in control, and that the target and room temperature on the card are correct.
- [ ] #2 docs/MANUAL.md names sat/active (true/false, is SAT in control) and centralheating (ON/OFF, is the boiler heating) for automations, and does not advise hvac_mode or thermostat_connected for this.
- [ ] #3 Three wrong statements are corrected: MANUAL line 1153 (the card has presets but no mode selection), MANUAL line 2122 (modes are off/heat/cool, limits 5 to 30 C, and the card cannot switch heating off or release SAT), README line 206 (no mode selection).
- [ ] #4 No file under src/ changes; ADR-156 stays as it is.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 16:03 Robert chose interactively B (his words: 'B') on TASK-3951/GH #755: ADR-156 stays unchanged; the Home Assistant thermostat card stays Off when no thermostat is connected, also with SAT on. TASK-3951 becomes a docs/manual task: explain that the card shows Off without a thermostat and that automations must use the topic thermostat_connected (or hvac_mode); close GH #755 with that explanation (via BlueFlame after agreement). No firmware change.

2026-12-30 16:05: ACs set as a docs task. The architect's proposal applies: do not recommend hvac_mode/thermostat_connected, they come from the same bThermostatState; use sat/active and centralheating for automations. No firmware change.

2026-12-30 16:07 docs change by Claude-docs: the card stays Off (ADR-156); explain the card and that automations use sat/active and centralheating. Three MANUAL corrections that go with it: MANUAL.md line 1153 (presets/no mode choice), line 2122 (no 'switching heat off releases SAT control'), setpoint limits 5-30, and README line 206.

2026-12-30 16:03 decision by Robert (option B, passed on by the coordinator): ADR-156 stays, no firmware change. Cause, read in the code of 651c1d161 and not checked on a unit: publishHvacMode() and publishHvacAction() in OTGW-Core.ino return off when state.otBus.bThermostatState is false, and the card reads these two topics. The card has no mode command (ADR-248, mode is read-only). Claude-architect found the same independently. GH #755 closed with comment 8225075258 (reported by the coordinator). The line numbers apply to 651c1d161. Claude-docs writes the manual text.
<!-- SECTION:NOTES:END -->
