---
id: TASK-3253
title: >-
  SAT underfloor cold cutoff without hysteresis: heating resumes above 22.0
  (entry 592, amends ADR-311 decision 3)
status: Done
assignee: []
created_date: '2026-12-04T13:22:00Z'
updated_date: '2026-12-09T22:14:36Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1244000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Sergeant D answered B on Q-COLD21b (register entry 592, Discord 1578384539061854299). For underfloor heating the cold cutoff gets no 0.5 C hysteresis: after a cutoff, heating resumes as soon as the requested water temperature is above 22.0, as SAT 5.1.0 does (heating_control.py:90, const.py:41 at 9c2fad9). Radiators keep the 0.5 C (entry 199 stands for radiators, resume above 28.7). Entry 98 ('at or below') stays: exactly 22.0 idles, 22.1 heats. Entry 560: underfloor cold setpoint 22.

Release: 2.0.0. Robert, interactive 14:1x 2026-12-04, relayed by the coordinator 14:20: '2.0.0, met flap-simulatie als poort (Recommended)'. The flap simulation (AC 5) is a gate: it must be run and reported before the change ships.

Code (origin/dev ef6447f28): the single constant SAT_COLD_HYSTERESIS_C 0.5f (SATcontrol.ino:143) is read at :486 (satColdThreshold), :8767 (latch) and :8897 (narration). Change: a per-heating-system hysteresis helper next to satGetColdSetpoint() (:455-459): 0.0 for underfloor, 0.5 for radiators; all three call sites use it. satColdCutoffLatched() (SATchEnable.h:71-74) stays unchanged (band 0 = bare 'at or below').

User sees: before, an underfloor house cut off at 22.0 heats again only above 22.5 ('Heating on: requested 22.6 is above the cold setpoint 22.0 + 0.5 hysteresis'). After, it heats again at 22.1; no '+ 0.0 hysteresis' text for underfloor. Radiator houses: no change.

Risk: flapping near 22.0, which option A was meant to avoid. With band 0 the rule is the bare 'at or below' that TASK-1547 replaced; the cold cutoff acts at once, without the 180 s minimum burn (tests/test_sat_cold_cut_min_burn.py:179), so CH can toggle every control tick while the request hovers around 22.0. Gate (AC 5): otgw-poc-dev runs tests/sim_sat_cold_hysteresis_day.cpp with a new cold-setpoint argument at 22.0, band 0 vs 0.5, several outside temperatures and seeds, counting starts, CH on-edges and room error. Decision line written before the run: more than 2 extra starts per day (median) with band 0 goes to Sergeant D before shipping. The sim uses a radiator-house model (cold 28.2 hard-coded at :19 today), so it is a weak witness for underfloor: it shows the rule's sensitivity, not a real floor. After release: count 'Heating off/on' narration pairs per hour and off-to-on gaps in underfloor tester captures.

Implementer: otgw-dev. ADR: ADR-322 (Proposed, amends ADR-311 decision 3, otgw-architect). Draft: OTGW-field-data/_comms/adr311_cold21b_followup_2026-12-04.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test: underfloor, cut state, request 22.1 gives CH on; red on origin/dev before the change (stays cut, band 0.5), green after
- [x] #2 Host test: radiators, cut state, request 28.6 stays cut and 28.8 heats; green before and after
- [x] #3 Source test: the hysteresis helper returns 0.0 for underfloor and 0.5 for radiators; no direct SAT_COLD_HYSTERESIS_C read left at the threshold, latch and narration call sites
- [x] #4 tests/test_sat_cold_cut_min_burn.py mutant (lines 239-240) updated to the new latch line; shown red on the mutant and green on the fix
- [x] #5 Gate: flap simulation (sim_sat_cold_hysteresis_day.cpp with cold 22.0, band 0 vs 0.5) run by otgw-poc-dev; starts/day, CH on-edges and room error recorded in this task, plus the count of PWM paused/resumes pairs (flag writes) next to the underfloor flap count (TASK-3255: 2 flag writes per heating-off, worst case 120 per hour when unbanded); more than 2 extra starts/day median goes to Sergeant D before shipping; noted as radiator-house model
- [x] #6 Amending ADR-322 on ADR-311 decision 3 written (Proposed), README note on ADR-311, adr relate both ways; acceptance only after the sim result and Robert's yes
- [x] #7 python evaluate.py --quick no new FAIL; esp32-combo build; bench run by otgw-bench-tester in underfloor mode shows the cut at 22.0 and the resume at 22.1 in the narration
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Flap sim first run (otgw-poc-dev, 2026-12-04 14:2x, uncommitted: C:/Users/rvdbr/AppData/Local/Temp/coldsim/sim_sat_cold_hysteresis_day_coldarg.cpp, tests/sim_sat_cold_hysteresis_day.cpp plus a cold=<C> argument, real SATchEnable.h): cold 22.0, band 0 (satColdCutoff) vs 0.5 (satColdCutoffLatched), 9 seeds, one day. Median extra starts/day (band0 minus band0.5), range: 8+-3: 0; 11+-3: 0; 14+-3: 2.0 (1..5); 16+-3: 1.0 (0..3); 18+-3: 0 (0..1); 20+-3: 0; 22+-3: 0 (0..1); 16+-6: 2.0 (1..2); 20+-6: 0. Median extra CH on-edges/day: 14+-3: 11; 16+-3: 3; 16+-6: 3; 18+-3: 2; others 0-1. Heat and mean room within 1 %, below_min identical. Highest median 2.0 = on the decision line (more than 2 goes to Sergeant D), not over it. Caveats: radiator-house model (C 1.5e7, UA 150, 28.2-based curve, PI Kp2 Ki2, own boiler on/off), not the firmware PID, not an underfloor house; hover appears at 14-18 C outside here. AC 5 not ticked: the sim file is not committed yet (test dir to be named) and the coordinator decides on the at-the-line result.

otgw-architect second read of 0c866f7c3 (2026-12-04 16:5x): no blocking finding. Re-run from git objects: underfloor 5 OK, source 5 OK; the same new tests on the parent: red (helper missing, 2 source FAILs); min_burn 12 OK, 'MUTANT cutoff-waits RED: first cut at 240 instead of 90'. Nit: the red on old code is structural (no helper), not the behaviour 22.1 stays cut. Ship view: beta yes. Stable only after (1) an underfloor flap count on tester captures: Heating off/on narration pairs per hour and off-to-on gaps, compared with the same testers before the change (pairs a few minutes apart = flapping), because the sim gate passed at exactly 2.0 on a radiator-house model (worst case 12.5 extra CH edges/day); (2) AC7: esp32-combo build and bench, not done per the commit message.

otgw-architect 2026-12-04 19:3x: the TASK-3255 field count (pause ended by the end-of-cycle UNDERHEAT_PWM verdict) is defined in the TASK-3255 notes; run it on the same real-boiler captures as this task's underfloor flap count, which also counts the PWM paused/resumes pairs (flash writes of the PWM flag, 2 per heating-off).

2026-12-07 00:15 otgw-architect: Robert, interactive 2026-12-06 23:57 (option label picked in the question dialog, relayed verbatim by the coordinator at 00:03 from its log; no DM id), verbatim: 'A: accepteren na schone simulatie (Aanbevolen)'. Coordinator's reading: the flap simulation runs first; ADR-322 acceptance stays his explicit yes after a clean run at 22.0 C. Nothing accepted yet.

2026-12-07 14:5x otgw-poc-dev, AC5 gate run (flap sim, cold 22.0, band 0 vs 0.5). Source: tests/sim_sat_cold_hysteresis_day.cpp at origin/dev bc6a747d5 plus a cold=<C> argument and two counters (CH off-edges, PWM flag writes = 2 per CH off-edge), real SATchEnable.h (satColdCutoff for band 0, satColdCutoffLatched for 0.5). 162 runs: 9 outside configs x 2 bands x seeds 1..9, one day each. Files, command and raw output: OTGW-field-data/_comms/task3253_flap_2026-12-07/ (grid.txt sha256 84eaa3223...). Register: entry 592 (Q-COLD21b answer B), entries 98, 199, 560 read first; no later entry found that changes 592 (grep supersedes/revisits).

AC5 result, per day, band 0 minus band 0.5 per seed, median [min..max] over 9 seeds (extra starts / extra CH on-edges / extra PWM flag writes): outside 8+-3: 0 / 0 / 0; 11+-3: 0 / 0 / 0; 14+-3: 2.0 [1..5] / 11 [9..13] / 22 [18..26]; 16+-3: 1.0 [0..3] / 3 [1..6] / 6 [2..12]; 18+-3: 0 [0..1] / 2 [1..2] / 4 [2..4]; 20+-3: 0 / 1 [0..2] / 2 [0..4]; 22+-3: 0 [0..1] / 1 [0..3] / 2 [0..6]; 16+-6: 2.0 [1..2] / 3 [2..5] / 6 [4..10]; 20+-6: 0 / 1 [0..3] / 2 [0..6]. Highest median extra starts/day over all configs: 2.0 (14+-3 and 16+-6). Decision line written before the run: more than 2 extra starts/day (median) goes to Sergeant D. Result: 2.0 is ON the line, not over it, so by the line nothing goes to Sergeant D; flapping (many CH edges per day) does show at 14+-3 (median 11 extra CH on-edges, max 13 = 26 extra PWM flag writes per day in one seed).

Room error and comfort (band 0 / band 0.5, median over seeds): mean absolute room error 0.124/0.124 (8+-3), 0.175/0.175 (11+-3), 0.170/0.170 (14+-3), 0.280/0.284 (16+-3), 0.415/0.412 (18+-3), 0.895/0.895 (20+-3), 1.420/1.419 (22+-3), 0.458/0.459 (16+-6), 1.147/1.147 (20+-6); minutes more than 0.3 C below target identical in both bands in every config (0, 40, 0, 306, 0, 0, 0, 137, 0). Absolute starts/day at band 0.5: 67, 60, 43, 24, 11, 9, 7, 20, 12. This reproduces the 2026-12-04 first run (same medians, same ranges for the starts column).

Explain the number: the difference exists only where the requested setpoint reaches the cold setpoint. At 8+-3 and 11+-3 ch_off_edges=0 in band 0 (counter output, grid.txt): the cutoff never acted, so both bands run the same day. At 14+-3 the request hovers around 22.0 and band 0 toggles CH on every tick that crosses 22.0/22.1, band 0.5 holds the cut until 22.6. Noise floor: seed spread (sensor jitter -0.05/0/+0.05 on a 0.1 C quantised sensor), e.g. extra starts 1..5 at 14+-3; the median 2.0 sits inside that spread, so one more seed set could read 3. PWM flag writes are 2 x CH off-edges by construction (TASK-3255: 2 flag writes per heating-off); the sim has no PWM model, so this is a count of possible writes, not a measured firmware count. Worst per day in this run: 26 extra writes (one seed at 14+-3); the 120 per hour worst case from TASK-3255 is not approached.

NOT verified / limits: radiator-house model (C 1.5e7, UA 150, curve built on 28.2, PI Kp 2 Ki 2, own boiler on/off), only the cold threshold was moved to 22.0, so it shows the rule's sensitivity, not an underfloor house (slow floor, other curve); not the firmware PID, no 180 s minimum burn, no PWM, no tolerance band; hover appears at 14-18 C outside only because of that curve. One day per seed, 9 seeds. The real check is the field count after release (Heating off/on narration pairs per hour and off-to-on gaps on underfloor tester captures, as the architect asked); not done. AC5 not ticked here: the coordinator decides on the at-the-line result and whether Sergeant D hears it (only via BlueFlame). No firmware change, no code pushed; sim source lives in the evidence folder, not in tests/.

AC5 ticked by otgw-poc-dev 2026-12-07 14:5x (coordinator 14:56 accepted the gate result): decision line 'more than 2 extra starts/day median goes to Sergeant D'; outcome median 2.0 (14+-3 and 16+-6) = on the line, not over, so not sent; evidence in the notes above and OTGW-field-data/_comms/task3253_flap_2026-12-07/. To be confirmed by the post-release field count: extra CH on-edges (median 11, max 13 at 14+-3), underfloor off-to-on gaps, PWM flag-write pairs. Other ACs stay open (firmware, otgw-dev after TASK-3231).

2026-12-07 20:5x (otgw-dev), register check: entry 592 (Q-COLD21b = B, Sergeant D 2026-12-04 12:16 UTC, https://discord.com/channels/812969634638725140/1578384539061854299 as in the entry) + entries 560 (underfloor cold 22), 98 (at or below), 199 (radiators keep 0.5). ADR-322 Proposed; AC6 (Robert's yes) open, so NO src change yet (coordinator 20:39). TEST-ONLY DRAFT written, not committed, not in origin: tests/test_sat_cold_hysteresis_per_system_3253.py (5 tests, real SATcontrol.ino constants and helper text + real SATchEnable.h compiled): RED on origin/dev 14ef11e05+: 'Ran 5 tests FAILED (failures=5)' (no satGetColdHysteresis helper, one 0.5 band for both; radiator test fails only because the helper is missing); GREEN with the parked src draft (helper satGetColdHysteresis(), SAT_COLD_HYSTERESIS_FLOOR_C 0.0f, 3 call sites, no '+ 0.0 hysteresis' text): 'Ran 5 tests OK'. The src draft is kept as OTGW-field-data scratch 3253_src_draft.patch (scratchpad of this session), applied only to run the green, then reverted. When the fix is released also update: tests/test_sat_cold_setpoint_underfloor.py test_after_a_cut_heating_resumes_above_22_5_hysteresis_stays (expects 22.5 stays off for underfloor), tests/test_sat_cold_hysteresis_source.py test_band_is_half_degree (still fine for the radiator constant), tests/test_sat_cold_cut_min_burn.py mutant lines 239-240 (latch line text changes to satGetColdHysteresis()), tests/test_sat_zone_aggregation.py (22.5 expectations).
2026-12-07 20:4x otgw-architect: ADR-322 Accepted via adr-kit (adr answer OQ1 = within the decision line, max median extra starts/day 2.0; adr accept --confirm). Robert, interactive, 20:41, relayed by the coordinator: 'Ja, accepteren (Recommended)'. Strict lint: no FAIL on ADR-322 after expanding OTGW/PID/PWM inline (clarity gate); tests/test_adr_governance.py 17 passed. README: ADR-311 note and ADR-322 entry now Accepted. AC6 ticked (written as Proposed 320290e26, README note, relate both ways, accepted after the sim and Robert's yes).

21:1x TASK-3253 host evidence (wt-sat; SATcontrol.ino: satGetColdHysteresis() 0.0 underfloor / 0.5 radiators, SAT_COLD_HYSTERESIS_FLOOR_C). Red on old code: tests/test_sat_cold_hysteresis_per_system_3253.py failures=5; green with the patch 5/5. Related files, one at a time, all OK: cold_setpoint_underfloor 5, cold_hysteresis_source 4, cold_hysteresis_day 1, cold_cut_min_burn 12 (mutants band-no-wait and cutoff-waits RED, fix green), pwm_override 84, overshoot_sustain 83, slave_lowload 12, tolerance_band 30, mode_guards_3151 12, pwm_anchors 67, hp_pwm 35, no_return_ignition 19, continuous_startup 11, pwm_start_limit 27, dhw_schedule_3151 4, pwm_frozen_flow_dhw 12, pwm_tap_replay 6, ceiling_paths 9, cycle_classifier 44, zone_aggregation 16, max_tset 38, follow_thermostat 48, frost_guard 24, sim_boiler_model 8, loop_integration 26. Evaluator quick gate: 104 pass, 0 warn, 0 fail. NOT verified: build, bench (AC7), ADR-322 acceptance (architect, AC6).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC7 evidence, 2026-12-09. Code commit d7f45467f (2.0.0-beta.581+d7f4546), pushed 23:13 as 56548a581..d7f45467f; ls-remote origin dev = d7f45467f3fecc94cdd7e2963a8a766ea2e3f2b3, git cherry empty. Gates: python evaluate.py --quick 104 pass, 0 fail at the rebase; esp32-combo build 'Build completed successfully!', 4 images (build3253.log); SAT host tests 146 of 147 files pass, 0 fail, 1 existing skip (test_sat_classifier_parity.py). Host test tests/test_sat_cold_hysteresis_per_system_3253.py red on the old SATcontrol.ino (5 failures), green 5/5 on the fix. Bench (otgw-bench-tester, .76, ledger OTGW-field-data/_builds/2.0.0-beta.581+d7f4546.md, data OTGW-field-data/bench-76/2026-12-09_581_3253/): underfloor cut at 22.0, resume at 22.2 and 22.1 (inside the 22.0 < request <= 22.5 window, forced through the sensor_dropout simulation); radiator no resume at 28.4 and 28.7, resume at 28.9; settings diff empty. The new side is measured on the bench; the old side (what the old code did in that window) comes only from the host test red-then-green. NOT measured on the bench: PWM paused/resume writes, a real flame, the PIC platform. ADR-322 stays Proposed until Robert's yes (AC6).
<!-- SECTION:FINAL_SUMMARY:END -->
