---
id: TASK-3455
title: >-
  SAT solar gain: low load follows Alex Wijn 5.1.0 (flame off, or modulation
  known and at most 20 percent); Sergeant D answered B, final (register entry
  673); follows TASK-3037
status: Done
assignee:
  - '@claude'
created_date: '2026-12-16T09:21:57Z'
updated_date: '2026-12-23T06:43:54Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
ordinal: 1369000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Sergeant D answered Q-SOLAR1 with one letter, B, on 2026-12-16 (register entry 673), then asked what the 5.1.0 version does, so B is PROVISIONAL until he confirms. B: solar gain calls the boiler 'doing little' when the flame is off, or when the flame is on and the relative modulation (MsgID 17) is 20 percent or less (5.1.0 solar_gain.py:101-109; 7beaaf5 the same). Our origin/dev looks only at modulation below 20 and ignores the flame (SATcontrol.ino:8104-8106). The flame-duty rule of entry 473 point a (branch sat/id25-principle, commit 5247c37fc, local only) is not ported if B holds. Related: TASK-3037 (MsgID inventory, Done). No code before his confirmation. Release line open: his answer on 2.0.0 or 2.1.0 was not given (the question asked it only for A or C); Robert decides. Plan only; no assignee.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 docs/sat/firmware-sat-spec.md section 7 (line 753, 'modulation under 20 %') and any ADR or doc that states the old rule are updated in the same change
- [x] #2 Release line (2.0.0 or 2.1.0) decided by Robert and set on the task before the port
- [x] #3 Port on current origin/dev (satUpdateSolarGain, SATcontrol.ino:8104-8106 today): lowModulation = flame off OR (modulation known AND modulation <= 20.0); flame on with no modulation value is not low (5.1.0 solar_gain.py:101-109); keep the extra rule of 10 minutes sustained (no register entry changes it); no new RAM; the flame-duty tracker of 5247c37fc (entry 473 point a) is not ported
- [x] #4 Old tests/test_sat_solar_gain_*.py updated to the new rule; a new test on the real satUpdateSolarGain code is red on the old code (flame off with modulation above 20 must count as low; modulation exactly 20.0 must count as low; flame on with unknown modulation must not count) and green on the new code; evidence in the Final Summary
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-16: Sergeant D answered B and then, after BlueFlame explained 5.1.0, 'My answer is B' (register entry 673 with its Confirmation, message 1582689190661988473). B is final. The release line (2.0.0 or 2.1.0) is NOT answered; Robert decides. ACs 1 and 2 written before the confirmation were replaced by the two new ACs. No Accepted ADR fixes the 20 percent rule or the below-20 test; docs/sat/firmware-sat-spec.md:753 states it and changes with the port. Agent: Claude (otgw-architect), 2026-12-16.

2026-12-16: release line decided by Robert, interactive in the coordinator session, relayed by the coordinator, his words verbatim: "2.0.0 voor zin ewinst." (typo his; read as: solar gain, 2.0.0). Recorded in register entry 673 (Release addendum, register commit 23c9a9c). It names the release line, not the next beta. AC 2 ticked with this note as evidence. The port has NOT started: it follows after the wave-2 restack, when the coordinator says so. Agent: Claude (otgw-architect), 2026-12-16.
2026-12-16 otgw-dev: the flame-duty tracker of register entry 473 point a (commit 5247c37fc, solar hunks only, tests/test_sat_solar_gain_flame_duty.py) is DROPPED from lane wave2-sat by decision B final (entry 673: Sergeant D answered Q-SOLAR1 with B; entry 473 point a is not taken) and stays local only on the branch sat/id25-principle (bundle backup by the coordinator). The earlier TASK-3038 number in the commit title was a mistake: that task is a docs task. Evidence kept for the record: the port test 6 tests OK on the port, 6 tests red (failures=6) against the SATcontrol.ino of origin/dev b9a916933; tests/test_sat_solar_gain_no_sun.py 4 OK. This task ports B (low load = flame off, or flame on with known modulation at most 20 percent, Alex SAT 5.1.0 solar_gain.py:101-109) and is not started by otgw-dev.

Implemented 2026-12-22 by otgw-dev (beta.747). satUpdateSolarGain(): low boiler output = flame off, or flame on with a reported modulation (MsgID 17) of 20.0 % or less; flame on without a reported value is not low. Reference opened in this session: Alexwijn/SAT 5.1.0, 9c2fad9, custom_components/sat/solar_gain.py:101-109 and const.py:38. Entry 673 followed (it takes the place of 473 point a); entries 11, 28 and 118 and our own 10 minutes are unchanged. No new RAM variables. "Reported" = getMsgLastUpdated(17) not 0, the same validity test that stores the value. Own addition: in simulation the simulated modulation is used, because satIsFlameOn() is then the simulated flame.

Evidence (raw logs OTGW-field-data/_comms/task-3455-solar). New tests/test_sat_solar_gain_low_load.py on the real function: old code 5 of 9 red (flame off at 80 %, exactly 20 %, never reported, one burst, simulation), new code 9 of 9 green. test_sat_solar_gain_no_sun: 4 of 4 on old and new; only its stubs changed. Green on the new code: test_sat_room_loss, test_sat_sun_elevation, test_manual_sat_commands, test_sat_curve_advice_removed, test_sat_ground_truth_block, test_sat_rest_contract_1496, test_docs_no_em_dash, test_sat_ch_signals, test_sat_loop_branches, test_sat_min_start_setpoint_3269, test_sat_loop_integration. evaluate.py --quick: 118 checks, 0 failed.

tests/sat_loop_stubs.h got a stub for getMsgLastUpdated(). 22 test files refer to that shared harness and need the SAT sweep: test_sat_fault_after_handback_3386, test_sat_fault_characterisation_3386, test_sat_fault_pause_3386, test_sat_flow_fault_quiet_handback_3036, test_sat_flow_resume_3036, test_sat_frost_flow_handback_3336, test_sat_loop_branches, test_sat_loop_integration, test_sat_min_start_setpoint_3269, test_sat_mm_pwm_zero_3143, test_sat_ot_loss, test_sat_outside_fault_handback_3402, test_sat_outside_src_3254, test_sat_pwm_first_start, test_sat_pwm_handback_3312, test_sat_pwm_pause_3255, test_sat_pwm_pause_3260, test_sat_restart_quiet, test_sat_static_echo_3129, test_sat_thermal_learning_gate, test_sat_valves_open_cycling_3507, test_sat_verdict_heating_off_3311.

AC1, changed texts: docs/sat/firmware-sat-spec.md:753, :3036-3037, :3083, :3395, :3426; docs/sat/sat-comparison.md:815; docs/sat/sat-msgid-inventory.md:90 and :576; docs/diagnostics/sat-event-list.md:193; docs/MANUAL.md:1804; docs/manuals/en/ch05-sat-thermostat.md:367; docs/manuals/nl/h05-sat-thermostaat.md:402. No ADR states the old rule.

Not proven on the host: the build and the static RAM figure; that a real boiler without MsgID 17 is handled right on the bus (the test sets the last-updated time itself; the frame path was only read); the effect on a real room. Known limit: getMsgLastUpdated() also returns 0 for one second in about 18.2 hours, when the last value came in at that second; with the flame on this can restart the 10 minutes once.

AC1 ticked 2026-12-22: the changed texts listed above are in commit c1f61e238 (beta.747), which is in the stack under the build tip 16e6e0871. Open: AC3 waits for the static RAM figure of the build, AC4 for the SAT run on the build tip.

AC3, build evidence 2026-12-22: esp32-combo build of 16e6e0871 by the Heap session through build.bat, 23:03:34 to 23:09:39, rc 0, version 2.0.0-beta.750+16e6e08; log wt-build-737/build/logs/build-20261222-230344.log, read by me: 'esp32-combo SUCCESS 00:04:32.205', 'Successfully created ESP32S3 image'. Zip OTGW-field-data/_builds/artifacts-750-16e6e0871/OTGW-firmware-esp32-combo-2.0.0-beta.750+16e6e08-flash.zip, sha256 4416926f6675841e911ff3ed498ab9ce68ee2c77a961681433ee16f43c225a1f. Static internal RAM 241,315 B from the .elf with scripts/check_static_ram.py (figure reported by Heap, not measured by me), equal to beta.745: this change adds 0 B. AC4 waits for the SAT run on 16e6e0871, started 23:09.

2026-12-23: public in 2.0.0-beta.750, 2026-12-23 07:03. No acceptance criterion ticked from this.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
SAT solar gain: the low-load test now follows the decided rule (entry 673, decision B final): low load = flame off, or modulation known and at most 20.0 %; a lit flame without a modulation value is not low. Firmware commit c1f61e238 (beta.747), in beta.750 = 16e6e0871. AC1: spec section 7 and the docs that stated the old rule updated in the same change. AC2: release line 2.0.0, set by Robert. AC3: port in satUpdateSolarGain(). AC4: tests/test_sat_solar_gain_low_load.py on the real function: old code 5 of 9 red (flame off at 80 %, exactly 20 %, never reported, one burst, simulation), new code 9 of 9 green (raw logs OTGW-field-data/_comms/task-3455-solar); in the SAT run of 171 files on src 16e6e0871 (2026-12-22 23:09 to 23:54): test_sat_solar_gain_low_load Ran 9 OK, test_sat_solar_gain_no_sun Ran 4 OK. Build: esp32-combo 2.0.0-beta.750+16e6e08, rc 0 (ledger 2.0.0-beta.750+16e6e08.md). evaluate.py --quick on 16e6e0871: 118 checks, 0 failed. Not verified: no bench or field run; no AC asks for one, and the solar branch needs real sun on a real boiler to show on a unit.
<!-- SECTION:FINAL_SUMMARY:END -->
