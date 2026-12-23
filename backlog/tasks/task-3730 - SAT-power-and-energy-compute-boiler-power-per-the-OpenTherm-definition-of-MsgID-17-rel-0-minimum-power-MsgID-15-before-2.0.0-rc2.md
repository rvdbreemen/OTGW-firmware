---
id: TASK-3730
title: >-
  SAT power and energy: compute boiler power per the OpenTherm definition of
  MsgID 17 (rel 0 % = minimum power, MsgID 15), before 2.0.0-rc2
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T08:57:00Z'
updated_date: '2026-12-23T13:50:42Z'
labels:
  - sat
  - energy
  - rc2-blocker
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3697000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive 08:56 UTC 2026-12-23: "Dat is helemaal waar, 0% modulatie betekent dat er minimaal gestookt wordt, niet dat het 00% is. Dat moet dus anders berekend worden." and interactive 08:57 UTC 2026-12-23: "Ik wil dat je dat doorvoert voor 2.0.0-rc2, zet de taak in de backlog om dat op te lossen voordat we naar rc2 gaan." Today: P = rel% / 100 * fBoilerCapacity, and 0 kW while the flame burns at rel 0 % (SATcontrol.ino:6399-6404). OT spec: MsgID 17 is 'Percent modulation between min and max' (docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md:1845); MsgID 15 is max capacity kW / min modulation % (:2356), stored in OTcurrentSystemState.MaxCapacityMinModLevel (OTGW-Core.ino:5551). New: P = Pmin + rel%/100 * (Pmax - Pmin), Pmin = minmod% * Pmax. Fallbacks to decide in the plan: MsgID 15 absent or 0 (keep fBoilerCapacity as Pmax; minmod from MsgID 15 low byte or a setting), and DHW (fDhwCapacity, :6395-6397). Dependents (grep src/OTGW-firmware/*.ino): fEnergyTotal (:6416), gas estimate (:6425), publishers sat/power, sat/energy_total, sat/energy_estimated_kwh, REST fields energy_kwh / energy_estimated_kwh (:5434-5440), persisted kWh counters (:4428-4476). SAT control does not read fCurrentPower, so boiler control is unchanged; the HA energy history gets a step (release note). Which boilers deviate from the spec stays for the field test TASK-3729.2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Plan with the MsgID 15 fallbacks shared with Robert before code
- [ ] #2 Red/green host test on the real satUpdatePower code (extracted, not re-implemented): flame on at rel 0 % with MsgID 15 = 24 kW / 20 % gives 4.8 kW; fails on the old code
- [ ] #3 Fallback tests: MsgID 15 absent or 0, DHW active, flame off
- [ ] #4 Build verifies, python evaluate.py --quick shows no new FAIL, prerelease bumped
- [ ] #5 Bench or field proof per the build ledger rules: sat/power at low load on a unit that reports MsgID 15
- [ ] #6 Release note line: the energy counters change scale from this build
- [ ] #7 A user setting for the boiler minimum (kW or %), used when MsgID 15 is absent or 0; NO_REL_MOD boilers handled
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23 settings check: the user can set the maximum (SATboilercapacity 1-100 kW, settingStuff.ino:1468; SATdhwcapacity :1469; SATboilerratedkw caps the gas estimate :1470) but there is NO setting for the minimum power or minimum modulation; the minimum comes only from MsgID 15 low byte (SATcontrol.ino:9468), and the boiler quirk table (SATcontrol.ino:225, SAT_QUIRK_MIN_MOD_10 for Geminox; SAT_QUIRK_NO_REL_MOD for boilers without MsgID 17) is relevant to the fallback. Plan must cover: a new minimum setting (kW or %) as fallback when MsgID 15 is absent or 0, and what to do for NO_REL_MOD boilers. A new setting touches settings JSON, REST and the web UI.

Robert, interactive 09:01 UTC 2026-12-23: "Als er een msgid 15 is, dan moet het minimum en maximum zelf ingesteld worden. Als de ID15 er niet is, of als er 0 uitkomt, dan moet het handmatig ingesteld worden denk ik. ... Volgens mij vragen we het vermogen van de ketel nu al tijdens de onboarding uit, voeg daar het minumum vermogen aan toe, als de gebruiker het NIET weet, geef dan die optie ook in het scherm (onbekend). Dan is de vraag of msd id 15 bestaat, en als dat niet bestaat, is er dan een manier om te komen tot een redelijke schatting van het minimum vermogen?" Code check: the SAT onboarding has the steps system, mfr, tuning, sources (v2.js, startSatOnboarding, steps array at about :10286) and does NOT ask the boiler capacity; satboilercapacity is only on the SAT settings page (v2.js:5187, :5248). So the plan adds a boiler step (max kW, min kW or %, both with 'unknown') to the onboarding. Order: MsgID 15 when present and non-zero fills both automatically; otherwise the user values; otherwise estimates (MsgID 15 absent and unknown: 20 % of max, the firmware's typical-combi estimate SAT_SIM_MIN_MOD_PCT, SATcontrol.ino:196). Also mind the boiler quirks: Ideal, Intergas, Nefit, Geminox are flagged SAT_QUIRK_NO_REL_MOD (SATtypes.h:98, SATcontrol.ino:225-230), so for them MsgID 17 may carry nothing and only flame time x an assumed power is possible.

2026-12-23 otgw-docs: plan OTGW-field-data/_comms/task-3730-plan_2026-12-23.md approved, all six choices option A, Robert, interactive 11:38: "Alle zes akkoord (Recommended)" (typed value wins over MsgID 15; unknown minimum = 20 % of the maximum, shown as estimate; kW; hot water same minimum, own maximum; no MsgID 17 = count the minimum while the flame burns; counters keep counting). AC1 ticked. No code before RC1.

2026-12-23 otgw-docs: TASK-3729.3 is closed as superseded by this task. Known limit, taken over: some boilers may report MsgID 17 as a percentage of the maximum; the new formula then reads too high. One unit has a minimum of 25 % and never went below 26.5 % in steady burning (0.6 h only, a sign, not proof). If 0 kW and "unknown" are different inputs, such a user types 0 and has the old formula back. TASK-3729.2 must show how many boilers do this.
<!-- SECTION:NOTES:END -->
