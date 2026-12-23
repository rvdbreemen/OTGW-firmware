---
id: TASK-3730
title: >-
  SAT power and energy: compute boiler power per the OpenTherm definition of
  MsgID 17 (rel 0 % = minimum power, MsgID 15), before 2.0.0-rc2
status: Done
assignee:
  - '@claude'
created_date: '2026-12-23T08:57:00Z'
updated_date: '2026-12-23T23:39:12Z'
field_updated_at:
  status: '2026-12-23T19:15:52.786Z'
  content: '2026-12-23T23:39:12.661Z'
labels:
  - sat
  - energy
  - rc2-blocker
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3697000
workflow_history:
  - at: '2026-12-23T16:44:11Z'
    checked: {ac: [2, 3, 4, 6, 7]}
  - at: '2026-12-23T19:00:13Z'
    checked: {ac: [5]}
  - at: '2026-12-23T19:15:52Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive 08:56 UTC 2026-12-23: "Dat is helemaal waar, 0% modulatie betekent dat er minimaal gestookt wordt, niet dat het 00% is. Dat moet dus anders berekend worden." and interactive 08:57 UTC 2026-12-23: "Ik wil dat je dat doorvoert voor 2.0.0-rc2, zet de taak in de backlog om dat op te lossen voordat we naar rc2 gaan." Today: P = rel% / 100 * fBoilerCapacity, and 0 kW while the flame burns at rel 0 % (SATcontrol.ino:6399-6404). OT spec: MsgID 17 is 'Percent modulation between min and max' (docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md:1845); MsgID 15 is max capacity kW / min modulation % (:2356), stored in OTcurrentSystemState.MaxCapacityMinModLevel (OTGW-Core.ino:5551). New: P = Pmin + rel%/100 * (Pmax - Pmin), Pmin = minmod% * Pmax. Fallbacks to decide in the plan: MsgID 15 absent or 0 (keep fBoilerCapacity as Pmax; minmod from MsgID 15 low byte or a setting), and DHW (fDhwCapacity, :6395-6397). Dependents (grep src/OTGW-firmware/*.ino): fEnergyTotal (:6416), gas estimate (:6425), publishers sat/power, sat/energy_total, sat/energy_estimated_kwh, REST fields energy_kwh / energy_estimated_kwh (:5434-5440), persisted kWh counters (:4428-4476). SAT control does not read fCurrentPower, so boiler control is unchanged; the HA energy history gets a step (release note). Which boilers deviate from the spec stays for the field test TASK-3729.2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Plan with the MsgID 15 fallbacks shared with Robert before code
- [x] #2 Red/green host test on the real satUpdatePower code (extracted, not re-implemented): flame on at rel 0 % with MsgID 15 = 24 kW / 20 % gives 4.8 kW; fails on the old code
- [x] #3 Fallback tests: MsgID 15 absent or 0, DHW active, flame off
- [x] #4 Build verifies, python evaluate.py --quick shows no new FAIL, prerelease bumped
- [x] #5 Bench or field proof per the build ledger rules: sat/power at low load on a unit that reports MsgID 15
- [x] #6 Release note line: the energy counters change scale from this build
- [x] #7 A user setting for the boiler minimum (kW or %), used when MsgID 15 is absent or 0; NO_REL_MOD boilers handled
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23 settings check: the user can set the maximum (SATboilercapacity 1-100 kW, settingStuff.ino:1468; SATdhwcapacity :1469; SATboilerratedkw caps the gas estimate :1470) but there is NO setting for the minimum power or minimum modulation; the minimum comes only from MsgID 15 low byte (SATcontrol.ino:9468), and the boiler quirk table (SATcontrol.ino:225, SAT_QUIRK_MIN_MOD_10 for Geminox; SAT_QUIRK_NO_REL_MOD for boilers without MsgID 17) is relevant to the fallback. Plan must cover: a new minimum setting (kW or %) as fallback when MsgID 15 is absent or 0, and what to do for NO_REL_MOD boilers. A new setting touches settings JSON, REST and the web UI.

Robert, interactive 09:01 UTC 2026-12-23: "Als er een msgid 15 is, dan moet het minimum en maximum zelf ingesteld worden. Als de ID15 er niet is, of als er 0 uitkomt, dan moet het handmatig ingesteld worden denk ik. ... Volgens mij vragen we het vermogen van de ketel nu al tijdens de onboarding uit, voeg daar het minumum vermogen aan toe, als de gebruiker het NIET weet, geef dan die optie ook in het scherm (onbekend). Dan is de vraag of msd id 15 bestaat, en als dat niet bestaat, is er dan een manier om te komen tot een redelijke schatting van het minimum vermogen?" Code check: the SAT onboarding has the steps system, mfr, tuning, sources (v2.js, startSatOnboarding, steps array at about :10286) and does NOT ask the boiler capacity; satboilercapacity is only on the SAT settings page (v2.js:5187, :5248). So the plan adds a boiler step (max kW, min kW or %, both with 'unknown') to the onboarding. Order: MsgID 15 when present and non-zero fills both automatically; otherwise the user values; otherwise estimates (MsgID 15 absent and unknown: 20 % of max, the firmware's typical-combi estimate SAT_SIM_MIN_MOD_PCT, SATcontrol.ino:196). Also mind the boiler quirks: Ideal, Intergas, Nefit, Geminox are flagged SAT_QUIRK_NO_REL_MOD (SATtypes.h:98, SATcontrol.ino:225-230), so for them MsgID 17 may carry nothing and only flame time x an assumed power is possible.

2026-12-23 otgw-docs: plan OTGW-field-data/_comms/task-3730-plan_2026-12-23.md approved, all six choices option A, Robert, interactive 11:38: "Alle zes akkoord (Recommended)" (typed value wins over MsgID 15; unknown minimum = 20 % of the maximum, shown as estimate; kW; hot water same minimum, own maximum; no MsgID 17 = count the minimum while the flame burns; counters keep counting). AC1 ticked. No code before RC1.

2026-12-23 otgw-docs: TASK-3729.3 is closed as superseded by this task. Known limit, taken over: some boilers may report MsgID 17 as a percentage of the maximum; the new formula then reads too high. One unit has a minimum of 25 % and never went below 26.5 % in steady burning (0.6 h only, a sign, not proof). If 0 kW and "unknown" are different inputs, such a user types 0 and has the old formula back. TASK-3729.2 must show how many boilers do this.

Evidence 2026-12-23. AC2, AC3, AC7: tests/test_sat_power_energy.py on the real code, 26 tests green; tests/test_sat_mqtt_state.py 33 green. AC4: beta.774 built from 32c9fd58b, exit 0, static RAM 241835 B (limit 241843), evaluate --quick 112 passed, 0 failed. AC6: CHANGELOG, section Changed. The host tests ran before the rebase on beta.772; the change itself is the same apart from version lines.

Bench 2026-12-23, bench-tester, OTGW32 without a boiler, frame replay, 772 first and then 774, ledger 2.0.0-beta.774+32c9fd5: MsgID 15 = 35 kW / 25 %, flame on, MsgID 17 = 0 % gives 8.75 kW in REST and MQTT (772: 0). Flame off gives 0. Setting 5 kW gives 5.00 and survives a restart. AC5 is for the bench-tester to tick.

Soak of beta.774 (32c9fd58b) on the OTGW Classic, run 1, 2026-12-23 17:54 to 18:54: 119 of 121 requests answered, 2 without an answer (cause unknown), no restart, no crash, no refusal. Lowest largest block 12276 B, in 772 15860 B. Findings from the source diff 8eac85405..32c9fd58b and the soak files; no new measurement, one boot per version.

(1) READ in the source: 774 adds no allocation that stays and no large one. New per publish: the small topic sat/boiler_min_power (SATcontrol.ino:6296); sat/power (:6082) can change more often in simulation, because it follows the simulated modulation (:6460). Per SAT stop one small sat/power message (:5650). Per hour nothing new. Static RAM 8 B less than 772.

(2) READ in the soak files: at rest the largest block of 774 returns to 18420 B every time (772: 17396 B) and the median free heap is equal (29032 and 29040 B). In samples where about 44 KB PSRAM is in use it drops to 15348 B; in 772 it stays 17396 B then. INFERRED from the timing, not measured: that load is the remote telemetry upload of every 60 s (RemoteTelemetryDevice.h:228).

(3) READ in the soak files: the lowest block of 774 was already 14324 B one minute after the boot (772: 17396 B). INFERRED: a different heap layout of that one boot, not a leak. OPEN: the step to 12276 B between 18:43:53 and 18:44:23, and the two unanswered requests. The bench-tester does two more restarts of 774 with a look at the first minutes.

AC5, otgw-bench-tester 2026-12-23: PASS on .76 (OTGW32), 2.0.0-beta.774+32c9fd5, .ino.bin sha256 3997551f29acbafcc1effee6241e8e4f0765e398bb6952443ed38c095a3f56f8. Same replay before and after: MsgID 15 = 35 kW / 25 %, flame on at MsgID 17 = 0 %. sat/power 0 on beta.772, 8.75 kW on beta.774. Values read from the unit's own MQTT send log on telnet. LIMIT: the frames come from a replay on the unit; no real boiler was attached, so a boiler that reports MsgID 15 itself was not tested. Evidence: ledger 2.0.0-beta.774+32c9fd5, OTGW-field-data/bench-774/pwr_772.out (before) and pwr_774.out, pwr_774b.out (after).

Robert, interactive 23:16 UTC 2026-12-23, on PR 748 (lane claude/great-ptolemy-pfpm8q, 'MsgID 15 wins' plus onboarding step) versus beta.774 on dev (32c9fd58bc, typed setting wins, satboilerminpower, bench PASS): "Dev houden, stap porten". beta.774 stays as it is; this replaces his 19:02 answer 'MsgID 15 wint' for the precedence. PR 748 is closed unmerged; the onboarding boiler step moves to its own task, ported to dev's names, after RC1.

2026-12-23, web page part (beta.776, on top of 774): own rows with name, unit and help for Boiler capacity and Minimum boiler power under Boiler data, the value in use with its source, and a step in the SAT wizard. A decimal comma in these two fields becomes a point before the save. Field names checked against SATcontrol.ino:5478 to 5485 and restAPI.ino:1821 and 4970. New test i18n-placeholders finds {name} where the page fills only {{name}} (red on the earlier texts of this task, green now).

2026-12-23, tests: sat-settings-tab-3284 and sat-rail-structure-3345 were red on beta.776 with 74 !== 73. The new row Minimum boiler power raises the number of SAT settings rows from 73 to 74; the fixed totals follow. The exact row lists per card, the real check, already matched.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
SAT power and energy now follow the OpenTherm definition of MsgID 17: 0 % is the lowest burning, not off. In beta.774 (32c9fd58b, on dev with b1156409c).

AC1: plan with the fallbacks confirmed by Robert, 2026-12-23. AC2 and AC3: tests/test_sat_power_energy.py on the real code, 26 green, red on the old code; run again on the merged tree 58bfac009. AC4: build exit 0, evaluate.py --quick 112 passed and 0 failed, static RAM 241835 B (8 under the limit). AC5: bench on the OTGW32, same replay: 8.75 kW on 774 against 0 on 772 at MsgID 17 = 0 % (ticked by the bench-tester). AC6: CHANGELOG and the release notes of beta.774. AC7: setting satboilerminpower in REST, MQTT and the settings page.

Not verified: a real boiler that reports MsgID 15 itself, hot water and the gas estimate on hardware, Home Assistant. Known limit: a boiler that reports its modulation as a percentage of its maximum reads too high; a minimum of 0.1 kW solves that. NOT in beta.774 and outside these criteria: the page part by otgw-webui (own label, unit, help text and translations) follows in beta.776; in 774 the setting is a bare row Boilerminpower in the card Other. The two unanswered requests in the first soak are not explained; the second soak had none.
<!-- SECTION:FINAL_SUMMARY:END -->
