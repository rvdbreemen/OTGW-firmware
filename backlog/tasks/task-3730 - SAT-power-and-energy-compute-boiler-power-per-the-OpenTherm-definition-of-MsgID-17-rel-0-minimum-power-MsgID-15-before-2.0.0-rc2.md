---
id: TASK-3730
title: >-
  SAT power and energy: compute boiler power per the OpenTherm definition of
  MsgID 17 (rel 0 % = minimum power, MsgID 15), before 2.0.0-rc2
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T08:57:00Z'
updated_date: '2026-12-23T19:33:00Z'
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
- [x] #2 Red/green host test on the real satUpdatePower code (extracted, not re-implemented): flame on at rel 0 % with MsgID 15 = 24 kW / 20 % gives 4.8 kW; fails on the old code
- [x] #3 Fallback tests: MsgID 15 absent or 0, DHW active, flame off
- [ ] #4 Build verifies, python evaluate.py --quick shows no new FAIL, prerelease bumped
- [ ] #5 Bench or field proof per the build ledger rules: sat/power at low load on a unit that reports MsgID 15
- [ ] #6 Release note line: the energy counters change scale from this build
- [x] #7 A user setting for the boiler minimum (kW or %), used when MsgID 15 is absent or 0; NO_REL_MOD boilers handled
- [ ] #8 Unit 6 (Robert 2026-12-23 'Meenemen in 3730', 'Splitsen'): register entry recorded and Sergeant D told first; then SATT_MIN_MOD and the simulated boiler follow the OT definition of MsgID 17
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan TASK-3730 (Robert's answers, interactive 18:39 UTC 2026-12-23: go-ahead, minimum in kW, fallback 20 % of max marked as estimated)

Unit 1, failing test first. Extract the power formula of satUpdatePowerEnergy() (SATcontrol.ino:6387, only caller :8971) into a pure function satBoilerPowerKW(flame, rel, dhw, pmax, pmin, dhwCap) in SATcontrol.ino, and a pure satBoilerLimits(id15, userMaxKW, userMinKW) that returns pmax, pmin and a source code (id15 / user / estimate). Host test compiles the real functions (extracted from the .ino, the pattern of the existing SAT host tests), not a copy: flame on at rel 0 with ID 15 = 24 kW / 20 % gives 4.8 kW; it fails on the old formula (0 kW).

Unit 2, the formula. P = pmin + rel/100 * (pmax - pmin) while the flame burns, 0 when it is off; clamp to [0, pmax]. Limits in this order (Robert, 2026-12-23): MsgID 15 high byte as pmax and low byte as min %, each used only when non-zero; otherwise the user values; otherwise pmax = SATboilercapacity (default 24) and pmin = 20 % of pmax (SAT_SIM_MIN_MOD_PCT, SATcontrol.ino:196), source estimate. DHW: today the code uses fDhwCapacity as the full scale while DHW is active (:6394-6397, comment: boilers scale rel to the active limit); new: pmax = fDhwCapacity when set, same pmin. fEnergyTotal and the gas estimate (:6412-6436) stay as they are and follow the new power.

Unit 3, the setting. New SATboilerminkw (float, kW, 0 = unknown, clamp 0 to SATboilercapacity) in SATtypes.h settings.sat, settingStuff.ino write (:457) and parse (:1468), restAPI.ino settings out (:2764, :4935), MQTT retained sat/boiler_min_kw next to sat/boiler_capacity (:6240). New read-only state: sat/boiler_limits_source (id15 / user / estimate), REST power block (:5433). SATboilercapacity keeps its meaning; ID 15 wins over it when present (Robert: "Als er een msgid 15 is, dan moet het minimum en maximum zelf ingesteld worden").

Unit 4, the onboarding. New step 'boiler' between mfr and tuning in startSatOnboarding (v2.js:10181, steps array): when the device reports ID 15, show the boiler's own values read-only ("read from your boiler"); otherwise two kW fields, each with a checkbox "unknown". commit() (v2.js:10231) posts satboilercapacity and satboilerminkw sequentially, as it does now (one POST in flight, rest_max_inflight rule). Settings page: satboilerminkw next to satboilercapacity (v2.js:5187, :5248). New i18n keys in v2.js and i18n/de, el, it, nl.json through the translate skill.

Unit 5, gates. bin/bump-prerelease.sh, ./build.sh esp32-combo, python evaluate.py --quick, python scripts/run_tests.py, bench request to the bench-tester (sat/power at low load on a unit that reports ID 15, and the onboarding step with and without ID 15). Release note: the energy counters jump (HA energy history gets a step).

Out of scope, separate question (SAT behaviour, Sergeant D decides): the auto-tune exclusion SATT_MIN_MOD compares MsgID 17 with the MsgID 15 minimum (SATcontrol.ino:7230-7234, minMod from :9467-9468). Per the OT definition the boiler is at its minimum at rel 0, so rel between 0 and minmod% (here 4.8 to 8.6 kW on a 24 kW boiler) is now excluded as 'minimum modulation' while it is above it. The simulated boiler (:7010, :7019) likewise treats rel as % of max with a floor of 20. Not changed by TASK-3730.

Open in the plan: boilers flagged SAT_QUIRK_NO_REL_MOD (SATtypes.h:98; Ideal, Intergas, Nefit, Geminox, SATcontrol.ino:225-230) may not send MsgID 17; for them the power is pmin while the flame burns (a lower bound), marked as estimate.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23 settings check: the user can set the maximum (SATboilercapacity 1-100 kW, settingStuff.ino:1468; SATdhwcapacity :1469; SATboilerratedkw caps the gas estimate :1470) but there is NO setting for the minimum power or minimum modulation; the minimum comes only from MsgID 15 low byte (SATcontrol.ino:9468), and the boiler quirk table (SATcontrol.ino:225, SAT_QUIRK_MIN_MOD_10 for Geminox; SAT_QUIRK_NO_REL_MOD for boilers without MsgID 17) is relevant to the fallback. Plan must cover: a new minimum setting (kW or %) as fallback when MsgID 15 is absent or 0, and what to do for NO_REL_MOD boilers. A new setting touches settings JSON, REST and the web UI.

Robert, interactive 09:01 UTC 2026-12-23: "Als er een msgid 15 is, dan moet het minimum en maximum zelf ingesteld worden. Als de ID15 er niet is, of als er 0 uitkomt, dan moet het handmatig ingesteld worden denk ik. ... Volgens mij vragen we het vermogen van de ketel nu al tijdens de onboarding uit, voeg daar het minumum vermogen aan toe, als de gebruiker het NIET weet, geef dan die optie ook in het scherm (onbekend). Dan is de vraag of msd id 15 bestaat, en als dat niet bestaat, is er dan een manier om te komen tot een redelijke schatting van het minimum vermogen?" Code check: the SAT onboarding has the steps system, mfr, tuning, sources (v2.js, startSatOnboarding, steps array at about :10286) and does NOT ask the boiler capacity; satboilercapacity is only on the SAT settings page (v2.js:5187, :5248). So the plan adds a boiler step (max kW, min kW or %, both with 'unknown') to the onboarding. Order: MsgID 15 when present and non-zero fills both automatically; otherwise the user values; otherwise estimates (MsgID 15 absent and unknown: 20 % of max, the firmware's typical-combi estimate SAT_SIM_MIN_MOD_PCT, SATcontrol.ino:196). Also mind the boiler quirks: Ideal, Intergas, Nefit, Geminox are flagged SAT_QUIRK_NO_REL_MOD (SATtypes.h:98, SATcontrol.ino:225-230), so for them MsgID 17 may carry nothing and only flame time x an assumed power is possible.

2026-12-23 otgw-docs: plan OTGW-field-data/_comms/task-3730-plan_2026-12-23.md approved, all six choices option A, Robert, interactive 11:38: "Alle zes akkoord (Recommended)" (typed value wins over MsgID 15; unknown minimum = 20 % of the maximum, shown as estimate; kW; hot water same minimum, own maximum; no MsgID 17 = count the minimum while the flame burns; counters keep counting). AC1 ticked. No code before RC1.

2026-12-23 otgw-docs: TASK-3729.3 is closed as superseded by this task. Known limit, taken over: some boilers may report MsgID 17 as a percentage of the maximum; the new formula then reads too high. One unit has a minimum of 25 % and never went below 26.5 % in steady burning (0.6 h only, a sign, not proof). If 0 kW and "unknown" are different inputs, such a user types 0 and has the old formula back. TASK-3729.2 must show how many boilers do this.

Robert, interactive 18:39 UTC 2026-12-23 (he asked: "Stel je vragen aan mij interactief."): plan go-ahead "Ja, plan uitwerken"; minimum asked in the onboarding in "kW"; fallback when MsgID 15 is absent or 0 and the user picks unknown: "20 % van max" (marked as estimated in UI and report).

Robert, interactive 18:46 UTC 2026-12-23: plan "Akkoord, uitvoeren". On the auto-tune exclusion SATT_MIN_MOD (SATcontrol.ino:7230-7234, minMod from :9467-9468) and the simulated boiler (:7010, :7019): "Meenemen in 3730" (offered alternatives: question to Sergeant D, or leave it). This is a SAT decision by Robert; per .claude/rules/sat-ground-truth.md it needs a register entry in docs/sat/decisions/sergeant-d-corrections.md BEFORE implementation. The register submodule is not checked out in this cloud session (private repo rvdbreemen/OTGW-sat-decisions, outside this session's GitHub scope).

Robert, interactive 18:47 UTC 2026-12-23: "Splitsen": units 1-5 (formula, setting, onboarding) now; the tuner and simulated-boiler change becomes unit 6 of TASK-3730 and starts only after the coordinator has recorded Robert's decision in the register and Sergeant D has been told through the comms session (he can still correct it).

Robert, interactive 19:02 UTC 2026-12-23, on the conflict between the 11:38 otgw-docs approval ('typed value wins over MsgID 15') and the 18:39/18:46 approval here ('MsgID 15 wins, read-only in the onboarding'): "MsgID 15 wint". This replaces the 11:38 choice on that point; the other 11:38 choices agree with the build (20 % estimate shown as estimate, kW, DHW same minimum own maximum, no MsgID 17 = minimum while the flame burns, counters keep counting). On the RC1 freeze ('No code before RC1'): "Lane-branch pushen": the code goes to branch claude/great-ptolemy-pfpm8q with a draft PR to dev; nothing lands on dev before RC1.

2026-12-23 evidence, units 1-4 (branch claude/great-ptolemy-pfpm8q). AC #2: tests/test_sat_power_energy.py compiles the real satUpdatePowerEnergy(), satBoilerLimits() and satActiveBoilerLimits() cut from SATcontrol.ino (types from SATtypes.h) with g++: 23 tests OK on the fix; with OTGW_SAT_INO=<SATcontrol.ino of 845ef3a351> FAILED (failures=11), among them test_rel_zero_with_flame_is_the_minimum_power (old code 0 kW, fix 4.8 kW at rel 0 % with MsgID 15 = 24 kW / 20 %). AC #3: cases MsgID 15 absent (20 % estimate), minimum byte 0 (user minimum), maximum byte 0 (SATboilercapacity), MsgID 15 wins over the settings, user minimum above the maximum capped, DHW uses fDhwCapacity as maximum with the same minimum, flame off 0, gas estimate follows; all pass. Two pre-existing cases changed on purpose: rel 50 % on 12 kW without MsgID 15 is now 7.2 kW (was 6.0). AC #7: setting SATboilerminkw (0-100 kW, 0 = unknown) in settings file, settings REST, POST allowlist, REST sat command boiler_min_kw, MQTT set command, retained sat/boiler_min_kw, settings page field (label and hint in en/nl/de/it/el), settings help; sat/status gains boiler_pmin_kw, boiler_pmax_kw, boiler_limits_source, boiler_max_source; MQTT sat/boiler_limits_source. Boilers without MsgID 17 (NaN) count the minimum while the flame burns. Onboarding: new step 3 of 5 'Boiler power' (tests/webui/sat-wizard-boiler-step-3730.test.mjs: 4 pass on the fix, 0 of 4 on the old data dir, error 'wizard button to-boiler'): read-only when sat/status reports id15, kW fields with 'I don't know' otherwise, validation (max 1-100, 0 < min < max), written at Finish, MsgID 15 values never written. Three existing wizard browser tests route through the new step and pass. i18n tests pass (i18n-lang, settings-help-pack-keys-2927, settings-help-translated-2927, onboarding-sat-i18n-3282, sat-settings-i18n-3284, sat-settings-tab-3284, i18n-no-hardcoded). Translations nl/de/it/el written in this session, not through the translate skill's adversarial reviews. Build: first attempt failed twice and was fixed: (1) Arduino prototype pass put satBoilerLimits() above its struct, type moved to SATtypes.h; (2) static_assert device/info floor > 7168 B (TASK-3652): OTGWState is copied whole into DeviceInfoSnap, so the limits are not kept in state but computed per emit (satActiveBoilerLimits). ./build.sh --target esp32-combo --firmware EXIT 0 at beta.773: flash 2338787 B (base 2338159, +628), RAM 140716 B (base 140692, +24). evaluate.py --quick: 0 FAIL. Freeze: nothing on dev before RC1 (Robert 19:02 'Lane-branch pushen'); the bench (AC #5) and the release note (AC #6) follow after RC1, on the rebuilt landing commit.

2026-12-23: lane commit 2d2f12c097 on claude/great-ptolemy-pfpm8q, draft PR https://github.com/rvdbreemen/OTGW-firmware/pull/748 (hold until RC1). Follow-up fixes in the full run: manual SAT command tables (docs/MANUAL.md, ch09 en, h09 nl) gained sat/boiler_min_kw; test_remote_telemetry_races failed only under -j 6 and passes alone. 21 other test files fail identically on a clean origin/dev worktree in this container (environment), not caused by this change. Open: AC #4 is to be re-run on the landing commit after RC1 (rebase, new bump); AC #5 bench by the bench tester; AC #6 release note; AC #8 unit 6 waits for the register entry.
<!-- SECTION:NOTES:END -->
