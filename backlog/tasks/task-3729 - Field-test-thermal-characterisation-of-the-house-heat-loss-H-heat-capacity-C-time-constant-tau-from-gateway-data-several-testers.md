---
id: TASK-3729
title: >-
  Field test: thermal characterisation of the house (heat loss H, heat capacity
  C, time constant tau) from gateway data, several testers
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T08:44:00Z'
updated_date: '2026-12-25T13:29:18Z'
field_updated_at:
  content: '2026-12-25T13:29:18.478Z'
labels:
  - sat
  - field-test
  - research
  - energy
dependencies: []
priority: medium
ordinal: 3692000
workflow_history:
  - at: '2026-12-25T13:29:18Z'
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive 08:44 UTC 2026-12-23: "Is er een manier om het thermisch vermogen te bepalen op basis van het stookgedrag, het vermogen wat je in een stookbeurt stopt, wat het kost om het huis op temperatuur te houden?" and "Ja, leuk, maar ik wil het uitgewerkt hebben, voor veld testen bij meerdere gebruikers." Goal: per tester house, H (W/K) from a daily energy signature, C (kWh/K) = H / k with the learned cooling coefficient k (SATcontrol.ino:8280-8300, k = H/C = 1/tau), the cost of holding the house at temperature, and energy per burn; validated against the gas meter. Builds on TASK-1883 (per-cycle identification on 31.5 h failed its guards; this uses weeks of daily data instead). Design and protocol: docs/field-tests/thermal-characterisation-protocol.md. Diagnostic only: SAT control does not read the power or energy estimate (only SATcontrol.ino:6399-6436 and publishers use fCurrentPower).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Protocol doc docs/field-tests/thermal-characterisation-protocol.md reviewed by Robert (his words quoted)
- [ ] #2 Every subtask Done or dropped by Robert (quoted)
- [ ] #3 Field report: per unit H, C, tau with 95 % interval, power-model verdict against the gas meter, and what limits each number
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Protocol and analysis design: docs/field-tests/thermal-characterisation-protocol.md, Robert reviews (AC 1). 2. TASK-3729.1 analysis tool, red/green on a synthetic house first, then one real telemetry bundle. 3. Comms: call to testers with coordinator-approved text incl. a separate gas-reading consent. 4. TASK-3729.2 field test Jan-Feb 2027, 5+ houses, 3+ boiler brands, 4-6 weeks, weekly telemetry pulls; field report. 5. Robert decides TASK-3729.4 (estimator on gateway or HA); SAT use of H/C is a Sergeant D question first. (TASK-3729.3 dropped, superseded by TASK-3730.)
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23 findings while writing the protocol: (a) the firmware power model is rel% x fBoilerCapacity and 0 kW at rel 0 % with flame on (SATcontrol.ino:6399-6404), while the OT spec defines MsgID 17 as 'Percent modulation between min and max' (OpenTherm-Protocol-Specification-v4.2.md:1845) -> TASK-3729.3; (b) fCurrentPower/fEnergyTotal are read only by the energy integration and publishers, not by control (grep of src/OTGW-firmware/*.ino); (c) remote telemetry carries every OT frame, SAT state and weather events but no gas readings, and the S0 pulses are explicitly never written (docs/telemetry/field-list.md:42), so gas readings need their own consent; (d) Monte Carlo of the daily fit (docs/field-tests/thermal-duration-mc.py, seed 1, 4000 runs): 95th percentile error of H is 11 % at 28 days with dT spread 4 K, 20 % with spread 2 K, 8 % at 42 days.

Robert, interactive 08:54 UTC 2026-12-23, on 'Akkoord met het protocol, zodat ik de analyse-tool (TASK-3729.1) bouw?': "Akkoord tool bouwen". TASK-3729.1 picked up.

2026-12-23 otgw-docs: TASK-3729.3 is dropped, Robert, interactive 11:44: "Sluiten"; the power model is built in TASK-3730 (plan approved 11:38), not decided after the field test. Step 5 of the plan below keeps only TASK-3729.4.

2026-12-25 otgw-docs, evidence opened and read back. #1: docs/field-tests/thermal-characterisation-protocol.md exists on dev. The question was "Akkoord met het protocol, zodat ik de analyse-tool (TASK-3729.1) bouw?" and Robert answered, interactive 08:54 UTC on 2026-12-23: "Akkoord tool bouwen".
<!-- SECTION:NOTES:END -->
