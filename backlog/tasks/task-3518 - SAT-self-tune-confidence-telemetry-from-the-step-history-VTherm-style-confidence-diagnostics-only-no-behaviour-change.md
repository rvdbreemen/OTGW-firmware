---
id: TASK-3518
title: >-
  SAT self-tune confidence telemetry from the step history (VTherm-style
  confidence, diagnostics only, no behaviour change)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-17T21:15:00Z'
updated_date: '2026-12-25T22:06:10Z'
field_updated_at:
  status: '2026-12-25T13:32:41.778Z'
  content: '2026-12-25T22:06:10.539Z'
labels:
  - sat
  - self-tune
  - diagnostics
milestone: 2.0.0
dependencies:
  - TASK-3508
priority: medium
ordinal: 1441000
workflow_history:
  - at: '2026-12-25T13:29:25Z'
    checked: {ac: [2]}
  - at: '2026-12-25T13:32:41Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
VTherm 13.0.0-alpha1 exposes a learning confidence (auto_tpi_manager.py, confidence = mean of min(Kint windows/15,1) and min(Kext samples,50)/50). Our tuner has no such number. Build one from the TASK-3508 step history plus a counter of counted-hour decisions since the last step: a settled share (hours held since the last step against a horizon) and a stability share (sign flips among the recent steps). Expose the number and its two parts on REST, MQTT and the SATTUNE log so the number can be explained. Diagnostics only: the tuner decision never reads it. Robert, 2026-12-17: 'Voer dit advies uit' on the recommendation 'eerst de confidence-telemetrie bouwen (geen gedragswijziging)'.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 confidence 0..1 with its two parts (settled share from counted hours held since the last tuner step, stability share from sign flips among the last steps) and the counted-hours-since-step counter, persisted with the step history
- [x] #2 Shown on REST /api/v2/sat curve_tune.steps, MQTT and the SATTUNEC log; docs/api updated
- [x] #3 Host test: the number on known step sequences, persistence across a reboot, and identical tuner decisions and output with and without it (old-vs-new on the TASK-3508 scenarios)
- [x] #4 esp32-combo build and evaluate --quick green; flash and RAM cost recorded
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Implementation: SatTuneHist gained bandHours (counted inside_band decisions since the last step, reset on a step and on a manual change); satTuneConfidence() = settled*stable with settled = min(bandHours/SAT_CT_CONF_HOURS 48, 1) and stable = 1 - flips/(k-1) over the newest k<=SAT_CT_CONF_STEPS 8 steps. Persisted in /sat_tune_steps.json, format v2 (parse requires band_hours). Exposed: REST curve_tune.steps {band_hours, settled, stable, confidence}, MQTT sat/curve_tune/steps/confidence, SATTUNEC log line per counted band hour (save every 6 band hours). The decision functions never read it.

AC1/AC3 evidence: tests/test_sat_tune_step_history_3508.py 16/16 OK (Confidence class: known sequences, reboot round-trip, v1 file rejected; NoBehaviourChange: origin/dev vs this tree on the TASK-3508 scenarios, identical output after stripping SATTUNES/SATTUNEC/HIST lines).

AC4 evidence: ./build.sh esp32-combo 2.0.0-beta.644+dc113c3 exit 0; RAM 146052 B (44.6%), app 2309600 B of 2424832 (95.2%, build WARN above 95% slot, TASK-1955). Against beta.643 (TASK-3508 alone: app 2307739, RAM 146028): +1861 B flash, +24 B RAM. evaluate --quick: Failed 0, health 99.1%. run_tests: 516 passed, 23 failed; all 23 are in the 24-file baseline that fails on a clean HEAD worktree (test_check_orphaned_test_refs now passes), so no new failure.

AC2 open: REST/MQTT output is compiled and documented (docs/api/MQTT.md, README.md, openapi.yaml) but not seen on a unit; needs a bench run by otgw-bench-tester (GET /api/v2/sat curve_tune.steps, MQTT sat/curve_tune/steps/confidence). This session has no bench access.

Renumbered from TASK-3516 on 2026-12-17 (merge of origin/dev): dev gave TASK-3516 to another task while this work ran. Code comments, tests and docs now say TASK-3518; older notes in TASK-3508/3509 and the coordinator handoff still say TASK-3516.

2026-12-17 PR #720 review (Codex, comment 4969282655): a manual coefficient change kept band_hours and confidence when no tuner step had happened yet (run 0), because the reset only ran when run != 0. Reproduced: new test Confidence.test_manual_change_resets_settled_without_any_step failed on the old code with (band_hours, confidence) (61, 1.0) instead of (0, 0.0). Fix in SATcontrol.ino: reset and save when run != 0 or bandHours != 0. test_sat_tune_step_history_3508.py all classes OK, test_sat_curve_selftune.py OK, build 2.0.0-beta.646 exit 0 (app 2309616 B, +16), evaluate --quick 0 FAIL.

2026-12-17 second PR #720 review finding (Codex, comment 4969363500): a manual coefficient change while self-tune or SAT was off kept band_hours and confidence, because the off and restart paths of satCurveTuneService() drop _sat_tuneManualPending before the reset. Reproduced: Confidence.test_manual_change_while_the_tuner_is_off_resets_settled failed on 1d2301a12 with (61, 1.0). Fix: a separate _sat_tuneHistManualPending, handled at the top of the service before the off path; only set once the service has run, so the boot settings load (default to stored coefficient) does not wipe the history (test_boot_settings_load_keeps_the_history, passes on old and new). Edge left: a manual change made while simulation is on resets the simulation history, not the real one. All step-history classes OK, test_sat_curve_selftune OK, build 2.0.0-beta.647 exit 0 (app 2309664 B), evaluate --quick 0 FAIL.

2026-12-17 Robert (interactive, in session 01PxtYRTnaMA3sEabz8p4Lnp): 'De selftuing mag echt alleen werken als de SAT aan staat en de tuner aan staat. Anders moet het gewoon uitgeschakeld zijn.' The fix for the second review finding (0a7271d1e) loaded and wrote the step history while the tuner was off; that is reverted. Now: while self-tune or SAT is off satCurveTuneService() returns before anything of the tuner, the step history included, is read or written; back on, the run and the settled count start over (the step ring is kept), like the window, so no confidence from before the pause comes back. Consequence: with the tuner off from boot, REST/MQTT show an empty step history until it is switched on. Evidence: Confidence.test_off_means_off and test_off_from_boot_never_loads_the_history fail on 0a7271d1e (hist writes 11 vs 10 while off; history read while off; (61, 1.0) after off/on) and pass now; HistoryRecords restart test updated to run 1 after off/on; NoBehaviourChange OK (tuner decisions identical to origin/dev in all scenarios, tuner_off_on included); test_sat_curve_selftune OK; convergence clock test OK. Build 2.0.0-beta.648 exit 0 (app 2309648 B), evaluate --quick 0 FAIL. This is a SAT decision by Robert: the coordinator should record it in the register (sergeant-d-corrections.md is not reachable from this session).

2026-12-22 otgw-docs: to In Review. Open: AC2. Correction to its wording: the confidence value is printed on the SATTUNEC log line (SATcontrol.ino:7934), not on SATTUNES (:7945), checked on origin/dev. It closes with one GET of /api/v2/sat (curve_tune.steps) from a unit on beta.706 with a ledger line; docs/api is already updated and MQTT was seen on a bench unit per the triage.

AC2 (2026-12-22): new text approved by Robert (question 26, DM 1584812436517683311, interactive 09:43: "A. Ja, alle drie (Recommended)"). Only the name of the log line changed, SATTUNES to SATTUNEC (SATcontrol.ino:7934). AC2 stays open: nobody has seen that line on a real unit yet.

2026-12-25 otgw-docs, evidence opened and read back. #2: REST and MQTT were read on a unit (build ledger lines of 2026-12-22 02:34 and 07:40). The log line was seen on a real gateway with 2.0.0-beta.823, in a remote telemetry download of 2026-12-24: "SATTUNEC band_hours=1 settled=0.02 stable=0.00 confidence=0.00". docs/api/MQTT.md, README.md and openapi.yaml describe the value. All criteria are ticked; stays In Review, Done is for the coordinator.

2026-12-25 otgw-docs, raw output opened: read by otgw-bench-63 on 2.0.0-beta.895 at 23:05, GET /api/v2/sat shows curve_tune.steps with band_hours, settled, stable and confidence, all at their start value. The SATTUNEC line and the MQTT value were not seen in this run: the line comes only after a counted hour inside the band. No criterion changes. Evidence: OTGW-field-data/bench-63/3518ac2/steps.out.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The self-tuning of the heating curve reports how sure it is: a number from 0 to 1 with its two parts. It is for diagnosis only and changes nothing in the control.

- #1: the number, its two parts and the counter are saved with the step history (notes of the build of beta.648).
- #2: read on a unit over REST and MQTT (build ledger lines of 2026-12-22 02:34 and 07:40). The log line was seen on a real gateway with 2.0.0-beta.823 on 2026-12-24. docs/api describes it.
- #3: tests/test_sat_tune_step_history_3508.py, 23 of 23 in the full test run of 2.0.0-beta.883; the decisions of the tuner are the same with and without it.
- #4: build and evaluate.py --quick green, flash and RAM cost in the notes.

Not verified: a high value on a real gateway. The value seen there was 0.00, because the tuner had counted only one hour. Follow-up: the field analysis is TASK-3508, #3 and #4. Done on the decision of the coordinator, 2026-12-25 14:32.
<!-- SECTION:FINAL_SUMMARY:END -->
