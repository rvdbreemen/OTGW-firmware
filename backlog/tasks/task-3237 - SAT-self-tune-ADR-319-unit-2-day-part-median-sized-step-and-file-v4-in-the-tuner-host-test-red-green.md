---
id: TASK-3237
title: >-
  SAT self-tune ADR-319 unit 2: day-part median, sized step and file v4 in the
  tuner (host test red/green)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-03T22:16:57Z'
updated_date: '2026-12-04 06:44'
labels:
  - sat
  - self-tune
  - adr-319
milestone: 2.0.0
dependencies:
  - TASK-3236
priority: high
ordinal: 1235000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-319 unit 2 of 4, milestone 2.0.0. Implement ADR-319 Decision 1-8 in SATcurveTune.h and satTuneCloseDay() (SATcontrol.ino:6935-6992 at c4e146d60): winPart[12] uint8 and winShape[12] float per counted hour; day-part from local time at the hour midpoint through the satAdviceToday() path (SATcontrol.ino:7442); E = mean of the per-part medians (at least 2 parts); every part with 2 or more hours agrees; the ADR-228 phase verdict has the same sign (0 = hold); step clamp(0.8*|E|/(mean shape/4), 0.05, 0.20); rounding and range clamp as today; empty window after a step; no-clock legacy path (0.05, reason no_clock_legacy); /sat_tune.json v4 (a v3 file is dropped); ADR-310 advice slots untouched. No heap, no String, no ArduinoJson. Test plan: design note OTGW-field-data/_comms/selftune_daypart_design_2026-12-03.md section 5.1.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 tests/test_sat_curve_selftune.py cases (a)-(f) of design note 5.1 call the real satTuneCloseDay(); cases (a), (b), (d) and (e) fail on the code before this task and pass after, both runs quoted
- [ ] #2 A full 12-hour window formats to under 1024 B in v4; a v3 file is dropped on restore
- [x] #3 The ADR-310 advice slot bytes are unchanged across a tuner step (asserted)
- [x] #4 The per-decision log line shows E, the per-part medians, the step and the reason
- [x] #5 python evaluate.py --quick shows no new FAIL; prerelease bump; esp32-combo build green
- [ ] #6 Host test on the real tuner block pins the shift (step x shape/4 per stored hour) and the 2-new-hours spacing: red on the ADR-319 emptying code, green on the fix
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
PLAN (06:31, otgw-dev; ADR-320 docs/adr/ADR-320-*.md, Decision 1-7 lines 95-114; ADR-319 Decision 1-4,6-8; design note 5.1 cases a-f). Register entries relied on (numbers only): 167 (0.2 per change, agrees), 303-306/313/315 (phase rules kept as the veto), 423 and 552 and 168 (reopened by Robert 23:38/23:42, ADR-320 'Register entries this reopens'), 564/566 (advice slots untouched). Conflicts: 423/552/168 are named in ADR-320 and decided by Robert; none unnamed. UNITS: (1) header SATcurveTune.h: SAT_CT_WINDOW_DAYS 6, SAT_CT_FILE_VERSION 4, SAT_CT_STEP_MAX 0.20, SAT_CT_DAMP 0.8, SAT_CT_MIN_PARTS 2, SAT_CT_NEW_HOURS_AFTER_STEP 2, SAT_CT_PART_NONE 0xFF; SatTune gets winPart[W] (uint8), winShape[W] (float), hourPart/hourShape (the closing hour, set by the glue), sinceStep (uint8); SatTuneDayOut gets E, the 4 part medians and counts, step. (2) SATcontrol.ino pure block: satTuneCloseDay() keeps the push/drop-oldest (now with part and shape), then ONE decision path per window: all parts known = part path (per-part medians of the hour means, E = mean of the medians, >=6 hours over >=2 parts else few_parts, |E| > 1.0 band else inside_band, every part with >=2 hours has the sign of E else parts_disagree, ADR-228 phase verdict has the sign of E else phases_disagree, step = clamp(0.8 x |E| / (mean shape/4), 0.05, 0.20), sinceStep >= 2 else wait_hours), any part 0xFF = today's rule exactly (phase decision, 0.05, window emptied) with the step reason no_clock_legacy. After a part-path step the AFTER-STEP RULE block (one small static function satTuneShiftAfterStep, named so TASK-3236's verdict can change it): every stored hour's mean moves by delta x shape_i/4 (delta = the rounded, clamped coefficient change) and so do its phase sums (ticks x the same), hours kept, sinceStep = 0. (3) glue: satTuneHourPart() outside the blocks (local time of the hour START = now minus the age of the closing hour, through the same isNTPtimeSet/localtime_r path as satAdviceToday(); night 22-06, morning 06-12, afternoon 12-18, evening 18-22; simulation and no clock give 0xFF); SATTUNED log line shows E, part medians, step, reason (AC4). (4) file v4: /sat_tune.json adds p<i> (part), h<i> (shape) and k (sinceStep); a v3 file is dropped (version equality, as v2 was); host test formats a full 6-hour window at the widest values and asserts < 1024 B. ADR-310: the tuner touches no advice slot; a test compares slot bytes across a step. NOT DECIDED BY ME / OPEN in ADR-320: day-part of an hour: I build START (Sweep v4, the ADR's 'main candidate'), as one constant, and the 3236 replay can still flip it; the ADR text must say which one is built before acceptance. Assumption stated: the no-clock path keeps today's rule with the NEW window length 6 (ADR-320 Decision 1 replaces the 12 for all paths) and its emptying. TESTS (red first on the unchanged code): extend tests/test_sat_curve_selftune.py with a stub clock (token H:<local hour>, -1 none) and the design-note cases: (a) 9 night hours +2.0 and 3 evening -1.5 style window of 6 (6 hours here: 4 night +2.0, 2 evening -1.5; plain mean +0.83 vs E = +0.25), (b) sizing (E +1.5 shape 17.4 -> 0.20; E +1.2 shape 24 -> 0.16), (c) phase veto with agreeing parts, (d) no clock = 0.05 legacy, (e) v4 round trip + v3 dropped + <1024 B, (f) advice slots unchanged, plus AC6: shift = step x shape/4 per stored hour and the 2-new-hours spacing, red on the emptying code. Existing 12-hour HourWindow tests are updated to the 6-hour window and v4 (they are the legacy path), legacy-timing tests stay as they are. Gates: python tests/test_sat_curve_selftune.py and the other sat tuner tests single-file on the laptop; full run_tests on the NAS via bench-tester; evaluate --quick; bump; commit; rebase; build via build.bat only in a slot the coordinator grants (commit charge < 82 %). SELF-REVIEW risks: (r1) the phase veto on a 6-hour window may kill the decide rate (ADR-320 Decision 4 names it; replay of 3236 measures it, not me); (r2) hour start vs midpoint (above); (r3) DST/clock jump moves a part boundary one hour, harmless; (r4) the no-clock path mixes with part-known hours after the clock gets set: it stays legacy until the 0xFF hours roll out (6 hours); (r5) sinceStep after a reboot is read from the file, a missing k means 2.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 23:5x re-cut (otgw-architect): implement ADR-320 (6 counted hours, minimum 6 hours over 2 day-parts, shift by step x shape/4 after a step and keep the hours, next decision after 2 new counted hours, cap 0.20, ADR-228 veto kept), unless the TASK-3236 verdict changes the after-step rule; then ADR-320 is updated first. Starts right behind 3236, not held for Sergeant D (Robert 23:38).

PROGRESS 06:56 (otgw-dev): committed 20d42d778 on origin/dev f64ff49e6, prerelease beta.536. Built to ADR-320 parameter table P1-P15 (architect rulings 06:34 and 06:39): constant block in SATcurveTune.h (KEEP 12, MIN_HOURS 6, MIN_PARTS 2, PART_AT_START 1, DAMP 0.8, STEP_MIN 0.05, STEP_CAP 0.20, AFTER_SHIFT 1, PENDING 2); ring stays 12 slots; clock path = satTuneDecideClock, no-clock/simulation = satTuneDecideLegacy (ADR-260 rule unchanged, reason no_clock_legacy); after-step rule = satTuneShiftAfterStep (one function, AFTER_SHIFT 0 gives the ADR-319 option B emptying).

EVIDENCE red: OTGW-field-data/_comms/task3237/red_before_95c8bc79f.txt: python tests/test_sat_curve_selftune.py DayPartTune on the unchanged tuner: Ran 12 tests, FAILED (failures=10). EVIDENCE green: green_after.txt (DayPartTune 14 OK at that time); now Ran 18 tests OK. Whole file: Ran 137 tests, OK (skipped=1). Other tuner files OK: test_sat_curve_advice 13, replay_gate 4, tolerance_band 30, cold_cut 12, pwm_override 84, sim_end_restore 6, fs_update_keep 38, cycle_classifier 44, closedloop 5, help_cadence 3, progmem_assets_deflated 4. evaluate.py --quick: 110 checks, 0 failed, 0 warnings (evaluate_quick.txt). File v4 widest case (12 slots, 10 s interval, +-49.5, shape 99.99): 986 bytes < 1024.

NOT VERIFIED yet: esp32-combo build (running), bench (simulation mode uses the legacy path by P15, so the new path is covered by the host tests on the real tuner block only), full run_tests on the NAS. Side effects: help text of satcurveselftune changed (settingsHelp.h, settingsHelpGz.h regenerated); scripts/sat_selftune_replay.py driver pins SAT_CT_LEGACY_REASON to phases_agree because the driver has no clock; manuals docs/manuals/*/ch05 and MANUAL.md still describe the 12 h / 0.05 / emptied rule and need the docs lane.

DECISION 07:09: Robert chose option B (DM 1578289785905352789); ADR-320 Accepted as B on dev (aa533ba71, register entry 591). The plan above (6 hours, day-part at the start, shift and keep, 2 pending hours) is replaced by the four constants of the one block in SATcurveTune.h: MIN_HOURS 12, PART_AT_START 0 (midpoint), AFTER_SHIFT 0 (window emptied after a step), PENDING_HOURS 0. KEEP 12, MIN_PARTS 2, DAMP 0.8, step 0.05-0.20, band 1.0 C, ADR-228 veto and the legacy no-clock path are unchanged. Option A stays tested as an explicit extra build in DayPartTune (OPTION_A prefix). AC wording that names 6 hours, shift or 2 pending hours is read as the A variant; the B values are asserted by test_adr320_constant_block_values.

ARCHITECT FINDING (review of 20d42d778): worst-case /sat_tune.json was above SAT_CT_FILE_BUF 1024, the writer cut the closing brace and satTuneParse dropped the file. RED: _comms/task3237/red_filebuf_1024.txt (DayPartTune.test_e_worst_case_v4_file_is_complete_and_restores_all_twelve_hours, 12 blocks, 1 s interval, 1800 ticks per phase, +-49.5, shape 99.99: 1023 bytes, no closing brace, FAIL). GREEN with SAT_CT_FILE_BUF 1280: 1034 bytes, complete, restored=12. Also raised KEEP_LIST /sat_tune.json to 1280 and KEEP_TOTAL_MAX 12800 to 13056 (the sum of the keep maxima would have broken the static_assert in the build; test_fs_update_keep caught it).

AC EVIDENCE 07:19: AC1 red_before_95c8bc79f.txt (Ran 12, FAILED failures=10 on the unchanged tuner) and green: tests/test_sat_curve_selftune.py Ran 138 OK (1 skipped), cases a-f run on the explicit option A build, the B defaults on the firmware's own constants. AC3 test_advice_slots_are_not_touched_by_a_step (source check: no advice symbol in the tuner block) plus test_sat_curve_advice.py 13 OK. AC4 test_sattunep_line_shows_e_part_medians_step_and_reason prints: SATTUNEP day=11 reason=phases_agree e=+3.00 pn=3.00 pm=3.00 pa=3.00 pe=3.00 hours=12 parts=4 step=+0.20 since=12. AC5 evaluate --quick 111 checks 0 failed; bump beta.537; esp32-combo build exit 0 07:10-07:17 (7 min), 2 x 'Successfully created ESP32S3 image', artifacts beta.537+f3b9e35 fresh at 07:16-07:17 (build.log in OTGW-field-data/_comms/task3237/).

AC2 and AC6 left open on purpose. AC2 says under 1024 B: the 12-slot window is 986 B at the 10 s control interval (the allowed minimum), but the architect's worst case at a 1 s tick interval is 1034 B in my test, so the buffer is now 1280 and the 1024 bound of the AC is superseded by his review (v3 drop is tested, test_e_file_v4_round_trip_and_v3_dropped). AC6 describes option A (shift and 2 pending hours); under Robert's B the default empties the window. The shift is tested on the explicit A build only; red/green against the ADR-319 emptying build was not run as such. Not verified yet: bench (boot, v4 file restore after OTA, advice slot), full run_tests on the NAS (running at the bench-tester, tar f3b9e3534).

NAS FULL SUITE (bench-tester, tar f3b9e3534, 07:13-07:33): 454 files, 425 passed, 27 failed, 24 equal to the 3210b environment baseline, test_capture_tool flaky under load (passes alone), test_beta_publish_pages fails on origin/dev aa533ba71 too. ONE real: tests/test_sat_tuner_convergence.py (I had missed it in my laptop single-file list). Cause: the harness has no clock, so the clockless ADR-260 rule runs and names its step no_clock_legacy (ADR-320 P12); the test asserted the old name phases_agree. Test wrong, code right: the rule itself is unchanged. Fix: the harness pins SAT_CT_LEGACY_REASON to phases_agree like the other tuner harnesses. RED (unfixed test, real tuner block): red_convergence.txt: AssertionError 'no_clock_legacy' != 'phases_agree', failures=1. GREEN: green_convergence.txt: Ran 5 OK. Other files that use the tuner blocks, run single on the laptop: cold_hysteresis_day 1, cold_setpoint_underfloor 5, log_to_csv 8, pwm_phase_telemetry 6, sim_thermal_learning 4, thermal_sim_persist 2, all OK.
<!-- SECTION:NOTES:END -->
