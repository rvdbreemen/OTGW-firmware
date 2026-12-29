---
id: TASK-3269
title: >-
  SAT minimum start setpoint: a user setting (default 22) that floors the CS
  only until the flame lights; PWM OFF keeps 10 (Sergeant D entries 561, 595,
  596)
status: Done
assignee:
  - sat-minstart
created_date: '2026-12-04T21:48:00Z'
updated_date: '2026-12-29T13:03:34Z'
field_updated_at:
  content: '2026-12-29T13:03:34.925Z'
  status: '2026-12-29T13:03:34.925Z'
labels:
  - sat
milestone: 2.0.0
dependencies:
  - TASK-3180
ordinal: 1249000
workflow_history:
  - at: '2026-12-24T01:27:46Z'
    checked: {ac: [1, 4, 5, 7, 8]}
  - at: '2026-12-24T09:23:37Z'
    checked: {ac: [2]}
  - at: '2026-12-25T08:53:41Z'
    checked: {ac: [3]}
  - at: '2026-12-25T09:42:25Z'
    unchecked: {ac: [3]}
  - at: '2026-12-25T12:45:46Z'
    checked: {ac: [3]}
  - at: '2026-12-29T13:03:34Z'
    from: In Review
    status: Done
    checked: {ac: [6]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Sergeant D: entry 561 (Q-MINSP1a A: a user setting for the minimum value that starts heating, default 22, related to the CS we send), entry 595 (Q-MINSP1c A: the lowest setpoint at which the boiler starts, used to light the flame) and entry 596 (Q-MINSP1b A: it applies only until the flame lights; after that SAT sends its own value; in the PWM off phase we still send 10). Release 2.0.0: register entry 600 (Robert, "I want these changes in the 2.0.0 firmware", 1578524314670604460, and "A", DM 1578525017971630142); entry 561's setting falls into 2.0.0 with it. Today the setting does not exist (grep of src/OTGW-firmware at fdeda84ac). Overlap with entry 7: satPwmFlameOffHold (SATcontrol.ino:1270-1278) already floors the pre-flame CS at the cold setpoint (28.2 radiators, 22 underfloor), and heating runs only with the request above that cold setpoint, so at the default 22 the new floor changes nothing on any path; it acts only when a user enters a value above the cold setpoint. Blocked: on TASK-3180 (same files) and on Sergeant D's answer to the stack question (AC8); not implemented before that answer, because it changes SAT control.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Setting SATminstartsetpoint (float, default 22) in SATtypes.h, settingStuff.ino write/read, REST settings list, MQTT setting command and retained setting topic, settingsHelp.h, web UI (data/v2.js), status JSON
- [x] #2 The floor is applied only on the pre-flame branches (!satIsFlameOn()), never inside satPwmFlameOffHold (it is called again after flame-on on the no-return path, SATcontrol.ino:1725 and satContinuousSetpoint): the PWM ON hold (:1715-1721), PWM ON without overshoot protection (:1714, prevCS), the continuous start hold (satContinuousSetpoint :2559-2565) and continuous without overshoot protection. The no-return window (entry 263: keeps the previous CS, :1720 and :2561), the TASK-1942 flood and a relight after a resumed pause (entry 593) are listed in the plan with their decision; a floor in the entry-263 window is a possible conflict and is not added without the coordinator's OK
- [x] #3 Never lifted: the PWM OFF phase CS 10 (satApplyPWM :1708-1711, entry 596), the cold cutoff CS 10 (SATcontrol.ino:8988-8993, entry 12), hot water (:1705), SAT off and the frost guard (entries 460, 461)
- [x] #4 Host tests on the real control code, red on origin/dev and green on the fix, with a user value above the cold setpoint (e.g. 35 on radiators; at the default 22 the old and new code agree): (1) PWM ON before flame-on: CS >= 35; (2) after satIsFlameOn() the CS is SAT's own value again (mutant: floor kept after flame-on goes red); (3) PWM OFF phase: CS 10; (4) cold cutoff: CS 10; (5) default 22 on radiators and underfloor: CS identical to origin/dev on every path (no behaviour change for users who set nothing)
- [x] #5 ADR: an amending ADR of ADR-199 (Accepted, cold state and CH-enable rule), Proposed, as entry 561's own task line names; README note on ADR-199; adr relate. Docs: firmware-sat-spec.md, manual en/nl, MQTT.md, REST docs
- [x] #6 python scripts/run_tests.py green, evaluate.py --quick no new FAIL, esp32-combo build; bench by otgw-bench-tester on a unit with the user value above the cold setpoint: CS at the ON start equals the floor until the flame-on edge, then SAT's own CS; PWM OFF phase CS 10; narration shows the floor
- [x] #7 Design (coordinator 2026-12-04 23:03): ONE value for all heating systems. Range: SAT_MIN_SETPOINT 10 (SATcontrol.ino:140) to SAT_MAXTSET_MAX 80 (SATtypes.h:541), the bounds of the max flow setpoint setting (settingStuff.ino:930); at run time the CS keeps the existing ceiling satEffectiveMaxSetpoint (SATcontrol.ino:425). Step 0.1, the CS resolution (satQuantizeTenths in satSendCS, SATcontrol.ino:700). Trigger: satIsFlameOn() (our reading of entry 596's "until the flame lights"). The no-return window of entry 263 gets no floor until Sergeant D says otherwise
- [x] #8 Stack rule (Sergeant D's decision, Q-MINSP2a option A, register entry 640; first written as our reading by the coordinator 23:03): the pre-flame floor is max(cold setpoint, user value), so entry 7's floor stays and the default 22 changes nothing for anyone. No question is left for him; the code follows entry 640
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 23:0x otgw-architect: scope confirmed by register entry 600 at 80e9571 (opened). Coordinator 23:03 decisions written into AC7 (one value, range 10 to 80 from existing limits, step 0.1, trigger satIsFlameOn(), no floor in the entry-263 window) and AC8 (stack as our reading, waits for Sergeant D). Amending ADR of ADR-199 stays Proposed (AC5).

2026-12-07 otgw-architect: ADR-332 written as Proposed via adr-kit (amends ADR-199; adr relate with ADR-199, ADR-305, ADR-311; README note on ADR-199). Encodes AC2/AC3/AC7 and the AC8 stack rule as Open Question 1 (max vs replace, Sergeant D) plus OQ2 (does the floor apply to the entry-348 return+18 hold). Not accepted; acceptance after OQ1 answer, host tests and Robert's yes. AC5 docs part (spec, manual, MQTT, REST) stays with the implementer.

lane sat-minstart started 2026-12-11, worktree wt-sat-minstart

2026-12-11 otgw-docs, on the coordinator's order. Robert's DM answer 'A' (verbatim, DM channel 1570160296146899116, reply id 1580815474344722605, to DM 1580735926638743625), relayed by the coordinator and recorded as register entry 634 with its interpretation: keep SATminstartsetpoint in 2.0.0; Sergeant D's open question first; this task starts after his answer; ADR-332 is accepted after the host tests (the DM advice was B, 2.1.0; he chose A). Correction of the DM text, checked in the register: OQ2 is Q-MINSP2b, answered A by Sergeant D (entry 619); OQ1 is Q-MINSP2a, his words without an option letter in entry 618 (not recorded as A), the re-ask (message id 1580510892246835294, as relayed) is unanswered. So ONE question gates this task: Q-MINSP2a, and it is a stable gate. ADR-332 is Proposed; the architect does the four gates with signer Robert; nothing is Accepted by otgw-docs. No code claim; no AC ticked.

ACs: 2026-12-12 otgw-docs, on the coordinator's order: AC8 updated, the stack rule is Sergeant D's decision (register entry 640), not our reading. No AC ticked, no other AC changed.

2026-12-17 otgw-dev: option A as decided by the coordinator on 2026-12-16 (ship the floor only where the register decides; the rest keeps the old value). The minimum start setpoint (setting fMinStartSetpoint, default 22, range 10 to 80) floors the control setpoint only BEFORE the flame lights, at two call sites in SATcontrol.ino: the PWM ON start hold (entries 561, 595, 596, 640) and the continuous start hold (entry 619). The stored holds stay unfloored, so after flame-on the old hold runs for fModSupDelay (20 s), and PWM OFF keeps 10 (entries 561, 595, 596).

FIVE CARRY BRANCHES keep their old value (no floor), line numbers at origin/dev c34a91ebf, SATcontrol.ino, as named by the architect: (1) PWM idle without a flow temperature, :1723-1724, hands over to satApplyContinuous whose flame-off branch returns pidOutput at :2587-2588. (2) PWM ON with overshoot protection off, :1735 (thermo-nova 7beaaf5 heating_control.py:385). (3) PWM ON in the no-return start-up window, :1741 (entry 263; thermo-nova heating_control.py:392-395). (6) continuous in the no-return start-up window, :2633. (7) continuous with overshoot protection off, :2650. The continuous branch at :2640 is not pre-flame and is out of scope. Reference only, Alex 5.1.0 at 9c2fad9: _compute_pwm_control_setpoint() heating_control.py:536-574 has no overshoot-protection test (the setting gates cycle end at :347 and the sustained-overshoot check at :357), and _flame_off_hold_setpoint_for() falls back to the flow temperature (:607-613) and returns without an override only when both are missing (:569-573). So the carry branches 2 and 7 differ from 5.1.0; whether to floor them is Sergeant D (question Q-MINSP4 is queued in the private register by the architect, recommendation A, not awaited). A later answer B would be a new task. The help text of the setting in every language pack, the manual (en and nl) and MQTT.md say that the floor is not applied in three cases: in the first minutes after boot until the return temperature is known, with PWM overshoot protection off, and while the flow temperature is unknown.

Evidence so far (host tests, not hardware): tests/test_sat_min_start_setpoint_3269.py 31 tests OK: floors on PWM ON and continuous for user values 22, 35 and 80, the five carry branches keep their old value, stored holds stay unfloored, only the helper reads the setting, and the limitation is in the help text and docs. Harness stubs fixed in test_sat_pwm_override, continuous_startup, no_return_ignition, ot_loss, restart_quiet and cycle_classifier (new fields bHeatingOff and fMinStartSetpoint; an old underfloor cold-start test expected 21.0, it is 22.0 as entry 592 says). Individually OK after the fixes: continuous_startup 11, cold_cut_min_burn 25, ot_loss 24, release_retry 5, pwm_start_limit 27, pwm_override 84, cycle_classifier 49, disable_handback 20, flow_missing_handback_3036 15, restart_quiet 21, telemetry_wire 18, no_return_ignition 19, no_return_startup 20. Full SAT sweep and evaluate --quick on the lane: pending at the time of this note. Bench check for the bench-tester (not run): PWM ON start with the setting at 35 sends a control setpoint of at least 35 until the flame lights and then the old hold for 20 s; with the default 22 the behaviour is identical to the build without this task. NOT verified: whole-image build, hardware. AC5 (amend ADR-332, which is Proposed) is the architect's.

2026-12-17 otgw-dev, final evidence. FULL run_tests.py -j 2 ran on commit 995bed17d: files 568, passed 565, failed 1, timeout 0, skipped 2, 5305 s; evaluate --quick 106 passed, 0 failed. The one red file was tests/test_progmem_assets_deflated.py: the committed settingsHelpGz.h was stale after the help text change (fixed by regenerating with webui_pages.write_asset_headers). A targeted run then found two more reds that the SAT sweep cannot see: tests/webui/settings-help.test.mjs and settings-help-pack-keys-2927.test.mjs, because the help text was too long (English 355 characters, limit 300; nl, de and el 380 to 433). The text is shortened in all four languages (284 to 298 characters), the three limitations are kept (first minutes after boot, PWM overshoot protection off, flow temperature unknown), the generated header is regenerated, and the 3269 test phrases are updated. The delta from the fully swept 995bed17d to the final commit is only: settingsHelp.h, i18n nl de el (the satminstartsetpoint help line), settingsHelpGz.h (generated) and test_sat_min_start_setpoint_3269.py (the phrase list). It is covered by the targeted list on the final commit, found with: git grep -l -E settingsHelp|settingsHelpGz|satminstartsetpoint|SATminstartsetpoint|min_start_setpoint -- tests (26 files, 2 need Chrome: lang-menu and sat-settings-tab-3284, the second ran earlier on the pre-shortening tree, neither re-run on the final tree). Result on the final commit: 18 Python files all OK (progmem_assets_deflated 4, min_start_setpoint_3269 31, rest_contract_1496 17, enabled_once_3340 27, and 14 more), 6 node tests without Chrome all OK (pack-keys 6, settings-help 29, translated 4, i18n-lang 6, sat-one-margin 6, trigger-bit-labels 5), evaluate --quick 106 passed 0 failed, and regenerating the asset headers changes nothing (git diff --stat empty, deterministic). NOT re-run on the final commit: the full 568-file sweep and the SAT sweep (the delta has no code), the two Chrome webui tests. NOT verified: whole-image build, hardware.

Moved to In Review 2026-12-17 under Robert's rule (interactive 08:45): code landed on dev as 1e26659c4 (SATminstartsetpoint floor; tests in test_sat_continuous_startup and test_sat_cycle_classifier); no AC is ticked yet; open ACs wait for: evidence ticks AC1 to AC4 and AC7 AC8 against the landed code, AC5 the amending ADR of ADR-199 plus docs, AC6 the gates and the bench by the bench-tester. Not re-run today.

2026-12-17 entry 672 fix (Sergeant D, Q-MINSP3 answered A; coordinator premise correction entry 677), lane/task-3269-floor. SATcontrol.ino: new satPreFlameCarryFloor() floors three pre-flame branches that had no start hold with max(cold setpoint, user value): PWM idle without a flow temperature (satApplyPWM hand-over to satApplyContinuous), PWM ON phase with overshoot protection off (the keep-previous-CS branch), and continuous mode with overshoot protection off. Applied only with the flame off, heating wanted (request above the cold threshold) and no hot water, so the PWM OFF phase (CS 10), the cold cutoff and hot water are never lifted. The value before the lift is kept in _sat_carryUnfloored and the control tick stores that as the previous CS, so the floor ends at flame-on (entry 596) and is not carried into later ticks.

Deliberately NOT floored, still open for Sergeant D (entries 672, 676, 677; TASK-3453): the no-return start-up window in PWM (return temperature unknown after boot, entry 263) and the same in continuous mode. Tests pin that a previous CS 20 comes back unchanged there.

Evidence (this session, 2026-12-17, wt-3269): tests/test_sat_min_start_setpoint_3269.py 37 tests OK on the fix; on the old origin/dev SATcontrol.ino (OTGW_SAT_INO) 6 FAIL (red); six mutants (drop each of the three floors, drop the flame guard, drop the user-value floor, drop the cold-setpoint floor) each FAILED (1, 4, 1, 1, 5, 3 failures). All 156 tests/test_sat_*.py one at a time: pass, except test_sat_pwm_override.py which had two tests asserting the old keep-previous-CS behaviour; both changed to entry 672 (test_start_tick_protection_off_floors_the_previous_cs_before_the_flame, test_solar_offset_lowers_the_requested_setpoint_before_the_mode_step) and the file is 84/84 OK. python evaluate.py --quick: 106 passed, 0 failed. python scripts/run_tests.py -j 2 at base 9139d5d14: 571 files, 569 passed, 0 failed, 0 timeout, 2 skipped. Not run: the combined esp32-combo build, any hardware or bench.

2026-12-17 PUSHED to origin/dev as 0811b1800 (the plumbing rebase of 074f9476c onto ef2ac90fd; git diff of src/ and tests/ between the two is empty; the soaked beta.642 image carries githash 074f947). Bench (otgw-bench-tester, unit .63, beta.642+074f947, 12:29 to 13:30, reported by the coordinator): bootcount flash+2 and constant, crashlog false, 0 poll errors, the SAT simulation ran 3 cycles. Stated plainly: the entry-672 pre-flame floor is proven on HOST tests of the real SATcontrol.ino code only; the bench run shows that the build boots and runs 60 minutes clean, it does NOT show the 3269 fix on hardware.

Open observations from that bench run, cause NOT established: one HTTP 503 on the first SAT GET (rest_503 0 to 1) and lost_cut 0 to 7 on remote telemetry. No AC of TASK-3269 is closed or ticked on these two; the TASK-3499 instrumentation (hd_min_* device/info fields) is the way to learn more about the 503.

2026-12-24, judged by otgw-dev by reading code, logs, ledgers and notes; no test was run again for this.
Ticked:
- AC1 "Setting SATminstartsetpoint": SATtypes.h:585, settingStuff.ino:429 (write) and :1408 (read), restAPI.ino:1788, :2802, :5145 and :5272, MQTTstuff.ino:766, SATcontrol.ino:5415 (status) and :6290 (retained topic), settingsHelp.h:137, data/v2.js:5263 and :5354.
- AC4 "Host tests on the real control code": 37 tests OK with the fix, 6 fail on the old code, six mutants red (notes of 2026-12-17).
- AC5 "ADR": ADR-332 Accepted 2026-12-16, amends ADR-199 (link in ADR-199:17, note in docs/adr/README.md:772); docs: firmware-sat-spec.md:3787, manuals en ch05:137 and nl h05:142, MQTT.md:520, openapi.yaml:5076.
- AC7 "Design": range 10 to 80 and default 22 in settingStuff.ino:1408 and restAPI.ino:1790; tests test_default_is_22_and_the_range_is_10_to_80. The no-return window has a floor now, by later decisions: register entries 672 and 681, ADR-359.
- AC8 "Stack rule": SATcontrol.ino:1332 to 1335, register entry 640.
Still open:
- AC2: the code part is met (floor only with the flame off, SATcontrol.ino:1825, :1838, :1845, :2804, :2824). The criterion also wants the flood of TASK-1942 and the relight of entry 593 listed in the plan with their decision. I did not find them in the plan.
- AC3 "Never lifted": tests show it for the PWM OFF phase, the cold cutoff and hot water. SAT off and the frost guard are in the text too, and I have no test for those. I add one or a citation later.
- AC6: bench.

2026-12-24 otgw-dev, the listing AC2 asks for. (a) No-return start-up window (entry 263): it has the floor, by the later entries 680 and 681 and ADR-359. (b) The flood of TASK-1942: no floor. satNoReturnFloodStep() stops as soon as the flame is off, so it only runs after ignition; it takes its value from satPwmFlameOffHold(), which holds no floor. (c) A relight after a resumed pause (entry 593): no rule of its own. The first ON phase after the pause goes through satApplyPWM() and meets the same pre-flame floor (ADR-332, 'Settled by earlier ADRs'). (b) and (c) are read in the code, not shown by a test of their own.

2026-12-24 otgw-dev: AC3 stays open. PWM OFF phase, cold cutoff, hot water and frost guard are shown by tests; SAT off has no test with this setting yet, it comes after beta.836.

AC3, otgw-dev, 2026-12-25 04:49: tests/test_sat_min_start_setpoint_3269.py 41 of 41 and tests/test_sat_frost_guard.py 34 of 34, nothing skipped. Per part, each with user values above the default: PWM OFF phase = test_pwm_off_phase_sends_10_whatever_the_user_value; cold cutoff = test_cold_cutoff_sends_cs_10_with_the_default_and_with_a_user_value_of_35 (22, 35 and 80); hot water = test_hot_water_keeps_the_previous_cs_whatever_the_user_value and test_continuous_hot_water_keeps_the_request_whatever_the_user_value; SAT off = test_sat_off_sends_no_control_setpoint_whatever_the_user_value and test_switching_sat_off_gives_the_boiler_back_and_no_floor_stays; frost guard = test_the_frost_guard_sends_30_whatever_the_user_value (22, 35 and 80: only CS=30.0 and CH=1). The last two parts run on the real control loop. Two wrong versions of the code are noticed: a floor on the frost guard, and CS=35 when SAT is switched off (test_a_floor_on_the_frost_guard_or_with_sat_off_is_noticed). Result files: OTGW-field-data/_comms/tests-after-rc2-20261224/result-3269-2026-12-25.txt and result-3269-frost-guard-2026-12-25.txt.

2026-12-25 otgw-docs: the tick of criterion 3 is taken back (coordinator, 10:42). The green run of 04:49 was on code from before TASK-3771. On dev (1a786d6cf) tests/test_sat_min_start_setpoint_3269.py is red: 39 of 41 pass, and the two tests of the frost guard fail (test_the_frost_guard_sends_30_whatever_the_user_value and test_a_floor_on_the_frost_guard_or_with_sat_off_is_noticed). The tick comes back after a green run on dev. Log: OTGW-field-data/_evidence/task-3839_2026-12-25/green11_1a786d6cf.log.

2026-12-25 11:29 (otgw-docs): the test is behind the firmware, the firmware is right in these cases. The class ColdCutoffLoop was run twice on the source of dev: with the test as it is, 2 of 5 are red again (test_the_frost_guard_sends_30_whatever_the_user_value and test_a_floor_on_the_frost_guard_or_with_sat_off_is_noticed). With a temporary copy in which only one step differs, 5 of 5 are green. The step: the test gives its room temperature with satHandleExternalTemp(value, false), as a live message does, and no longer writes the state variables itself. Since TASK-3771 the frost guard keeps its own copy of a live value. Repair in the test file: the command "extroom" of its driver; otgw-dev has it. Criterion 3 stays open until the repaired test is green on dev. Logs: OTGW-field-data/_evidence/task-3839_2026-12-25/, files 3269_repeat_on_dev_red.log, 3269_test_with_live_message.log and p3269_temporary_copy.py.

2026-12-25 otgw-dev: the test is repaired in e462814e4, on dev. Its driver command "extroom" now gives the room temperature with satHandleExternalTemp(), the function that REST and MQTT call, so the frost guard gets its own copy of the value. No firmware change. On the source of dev: the old test has 2 red tests, exactly the two of the frost guard; the repaired test is green, 41 of 41, nothing skipped, with every test that the note of 04:49 names per part of criterion 3. Two wrong versions are noticed by test_the_frost_guard_sends_30_whatever_the_user_value: a floor on the frost guard (CS=35 instead of 30) and a guard that never gets the value (no CH=1). tests/test_room_temp_five_minutes_3771.py: 33 of 33. The run was on the source of fca054c11; between that commit and e462814e4 nothing in src/ or tests/ changed except this test file. tests/test_sat_frost_guard.py was not run again today. Host tests, no hardware. Logs: OTGW-field-data/_comms/task-3269-20261225/.

2026-12-25 otgw-docs: criterion 3 ticked again, after reading the logs. tests/test_sat_frost_guard.py: 34 tests OK on 240132f1c (01:29 on 25 December, _evidence/cand-883/result.txt). That commit has the change of TASK-3771 in it, and src/ on dev is still the same.

2026-12-25 otgw-docs, evidence opened and read back. #6 stays open. Bench by otgw-bench-tester on bench unit .76 (OTGW32 without PSRAM), 2.0.0-beta.895+ede7828, ledger of that build. The bench part passes in the SAT simulation with the value 40. Files: OTGW-field-data/bench-76/2026-12-25/tri/sat/sat895.out and OTGW-field-data/bench-76/2026-12-25/tri/sat_round2.out, ledger 17:34.
- First ON start: CS=40.0 until the flame, then 38.0 and SAT's own 19.8. The control run with 22 gave 38.0.
- 2 warm starts: SAT's own CS was higher (51.8 and 59.4), so the floor did nothing there, as intended.
- 2 PWM OFF phases: CS=10.0 and CH=0. The narration shows 40.
Not run for this: run_tests, evaluate and the build that #6 also names.

2026-12-29 otgw-docs, final closure pass: #6 ticked, all 8 ACs ticked, Done. Evidence for #6: (a) bench by otgw-bench-tester on unit .76 on 2.0.0-beta.895+ede7828 passed per the notes of 2026-12-25 (first ON start CS=40.0 until the flame then 38.0 and SAT's own 19.8, control run 22 gave 38.0; 2 warm starts CS 51.8/59.4 the floor idle; 2 PWM OFF phases CS=10.0 CH=0, narration shows 40; sat895.out, sat_round2.out, ledger 17:34); (b) production build 2.0.0+4391a16 exists (release/2.x 4391a1670, buildledger check --for publish green, esp32-combo app 2357792 B fs 655360 B); (c) evaluate.py --quick on origin/dev 49aabb4ec: 124 checks, 115 passed, 0 failed, 1 warning, health 99.2%; (d) full round rc5c-full2 (1004 files, 998 passed, 1 external test_release_assets_3116 fixed cc215229d and rerun green, 4 timeouts all PASS individually, alone 3 and defender 5 PASS; details _evidence/rc5c-full2/rerun_summary_2026-12-29.txt).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
All 8 ACs ticked. Setting SATminstartsetpoint (float, default 22, range 10-80) floors the CS only before the flame lights on the PWM ON and continuous start holds, stacked as max(cold setpoint, user value); PWM OFF/cold cutoff keep 10; host tests red on dev and green on the fix; ADR-332 amending ADR-199; docs en/nl, MQTT and REST; bench on .76 on beta.895 confirms the floor until flame-on, then SAT's own CS, PWM OFF CS 10, narration shows the floor. #6 closed on the 2026-12-25 bench, build 2.0.0+4391a16, evaluate 115/0 and the rc5c-full2 round with reruns.
<!-- SECTION:FINAL_SUMMARY:END -->
