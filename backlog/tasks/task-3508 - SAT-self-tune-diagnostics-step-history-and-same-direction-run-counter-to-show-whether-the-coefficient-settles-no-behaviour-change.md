---
id: TASK-3508
title: >-
  SAT self-tune diagnostics: step history and same-direction run counter, to
  show whether the coefficient settles (no behaviour change)
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-17T16:15:00Z'
updated_date: '2026-12-25T13:29:23Z'
field_updated_at:
  content: '2026-12-25T13:29:23.434Z'
labels:
  - sat
  - diagnostics
  - self-tune
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1413000
workflow_history:
  - at: '2026-12-25T13:29:23Z'
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Lesson from VTherm 13.0.0-alpha1 auto-TPI: its learning has a growing weight w=min(n+2,50), a trend counter of consecutive same-direction steps, and a completion state (15 Kint windows with |trend|<5 and 50 Kext samples), after which only a slow EMA may follow (auto_tpi_manager.py:448-470, 1057-1067, 1367-1444). Our curve self-tune (SATcurveTune.h, ADR-320) steps by clamp(0.8*|E|/g, 0.05, 0.20) (SATcurveTune.h:76-78) for as long as it runs; no converged state or oscillation counter was found in SATcurveTune.h. Before any behaviour question, measure: expose per-step history (time, old/new coefficient, step, sign, day-part mix) and a same-direction run counter on REST/MQTT and the SATTUNE log, then analyse at least two testers' multi-week captures for settling versus wandering. Diagnostic only: no change to the tuner decision or to CS/MM/CH.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Step history ring (at least the last 16 steps: time, old and new coefficient, step size, sign) and a same-direction run counter on REST /api/v2/sat and MQTT, persisted across reboot
- [x] #2 Host test: identical tuner decisions and CS/MM/CH output with and without the diagnostics, on the existing self-tune fixtures
- [ ] #3 Field analysis of at least two testers' captures of 2+ weeks: per unit the coefficient path, step count, sign flips and whether it settles, with the numbers and their noise floor in the task notes
- [ ] #4 Conclusion recorded: either no convergence problem (close TASK-3509 as not needed), or the evidence handed to TASK-3509 for the Sergeant D question
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Part of the feature-parity epic TASK-3514 (2026-12-17): this task closes a VTherm 13.0 / SAT 5.1.0 parity gap and counts toward re-scoring the comparison tables.

2026-12-17 implementation (beta.643). Ring of the last 16 tuner steps (Unix time, old and new coefficient x100; step and sign derived), signed same-direction run counter, step count and sign-flip count: SatTuneHist in SATcurveTune.h, pure functions satTuneHistAdd/Break/At/Format/Parse in the satCurveTune pure block, glue in satTuneRollHour (after the decision and its write) and satCurveTuneService (load once per boot and on each simulation switch; a manual change sets run 0 and writes the file). Own file /sat_tune_steps.json, so the v4 window file is unchanged. REST /api/v2/sat curve_tune.steps {count, run, sign_flips, history[{at,old,new,step,dir}]}; MQTT sat/curve_tune/steps/{count,run,sign_flips} and steps/history (JSON, same text as the file); log line SATTUNES. Simulated steps live in RAM only. One shared 512 B text buffer with an ADR-090 RAII guard.

Found and fixed on the way: satTuneJsonNum() built its search pattern in char pat[12], which cuts off "sign_flips": (13 chars) and "last_sign": (12); now pat[16]. The window and advice keys are short, so their parse results do not change (both suites green).

Evidence AC2: tests/test_sat_tune_step_history_3508.py NoBehaviourChange compiles the tuner from origin/dev (before this task) and from the working tree and runs 6 scenarios (clock raise/lower, manual change, no clock, simulation switch, tuner off/on, excluded and mixed hours) plus a reboot: every log line, the coefficient, the settings writes and the window-file writes are identical; only the new SATTUNES/HIST lines differ. tests/test_sat_curve_selftune.py 139 tests OK on the new code (1 skip pre-existing: needs OTGW_TUNE_BASE_REV).

Evidence toward AC1 (host, real code): HistoryRecords 9 tests OK: run +3 after three raises, flip counted on a direction change, run 0 after a manual change without a flip, ring keeps the newest 16 oldest first (20 steps), at = 0 without a clock, persists across a reboot and a tuner off/on, simulated steps never written, invalid files start empty, widest file text 446 B < 512. NOT yet verified: the REST and MQTT output on a device (compiled, not exercised). Needs a bench run of beta.643 by the bench-tester with the simulation tune_hour event, checking /api/v2/sat curve_tune.steps and the four MQTT topics, then a reboot. AC1 stays open until then.

Gates 2026-12-17: ./build.sh --target esp32-combo --firmware: SUCCESS, 2.0.0-beta.643+566aa06, app 2307739 B of 2424832 (95.2 %), static RAM 146028 B. Baseline beta.642 (same HEAD, worktree build): app 2304223 B, RAM 145204 B, so +3516 B flash and +824 B RAM. python evaluate.py --quick: 106 passed, 0 failed, 1 warning (SAT reference snapshot not checked out, pre-existing). python scripts/run_tests.py: 515 passed, 24 failed; the same 24 files fail on a clean HEAD worktree (missing rcssmin, host stubs, etc.), so no new failure. Build in this cloud session needed two environment workarounds (penv platformio from PyPI, proxy CA in penv certifi); see .wolf/buglog.json.

AC3/AC4 not possible in this session: OTGW-field-data is not in this container. Model evidence for AC4 is in TASK-3514: the ADR-320 clock path settles in 1-2 days without noise and hunts about +-0.2 around the right coefficient under an hourly random disturbance of 0.4 K/h (22-38 steps and 14-26 sign flips in 120 days). The field step history from this task decides whether real houses see that.

Correction 2026-12-17: the clock-path convergence test referred to above as TASK-3514 is TASK-3515 (tests/test_sat_tuner_convergence_clock_3515.py); TASK-3514 on dev is the feature-parity epic.

2026-12-17 merge of origin/dev: TASK-3515 (convergence test) is now TASK-3517 and TASK-3516 (confidence telemetry) is now TASK-3518; dev reused the old ids. The test file is tests/test_sat_tuner_convergence_clock_3517.py.

2026-12-22 otgw-docs: to In Review. Code is on dev and in public beta.694. Open: AC1 (one REST and MQTT read on a unit, can share the run with TASK-3518 AC2), AC3 (captures of at least two testers over 2 weeks or more, earliest about 2027-01-04) and AC4 (follows AC3). Gap reported by the triage, not checked by me: /sat_tune_steps.json is not in the filesystem-update keep list, so a filesystem update erases the history AC3 needs.

2026-12-22 otgw-dev-2 (beta.711): /sat_tune_steps.json was in no keep list, so every filesystem update erased the step history that AC3 needs. Added to KEEP_LIST (512 B = SAT_CT_HIST_BUF), to MIGRATE_KEEP_FILES in flash_otgw.bat and flash_otgw.sh; the total cap goes from 12608 to 13120 B (the maxima add up to 12956 B). The copies take heap only during the update and only for the real file sizes.

Evidence 2026-12-22: tests/test_fs_update_keep.py 3 failures with the old lists, 39 OK with the new; a new test ties the limit to SAT_CT_HIST_BUF. tests/test_migrate_keep_list.py 7 OK, tests/test_flash_migrate_restore_retry.py 12 OK. Not verified: a filesystem update on a unit.

2026-12-22 otgw-dev-2, bench finding on beta.721 (.63), reported by the coordinator: after a filesystem OTA /sat_tune_steps.json was gone (404) and reboot_count.txt went from 40 to 1. Likely cause, NOT proven until the repeated OTA with telnet shows 'not kept: low heap': _keepFiles() copies a file only while the largest internal block is at least 8192 B above its length, and .63 stood at 7668 B. The rule dates from 41b4d3b5c (2026-10-22), not from this task. It would also explain a loss of the self-tune window, Dallas names, markers, PWM flag and reboot log; the other SAT state is written back from RAM.

Fix prepared 2026-12-22 (local, not built): _keepFiles() takes the copy from PSRAM first; the reserve counts only for a copy from the internal heap. .63 has PSRAM (bench ledgers 660, 704, 705, 706). Host test tests/test_fs_keep_low_heap_3508.py on the real keep code, largest block 7668: old code 0 of 12 files back, fix 12 of 12, no internal allocation, nothing leaked; test_fs_update_keep 39 OK (WSL g++). Limit: a board without PSRAM (.76) is unchanged and still loses these files when its largest block is below 8192 B plus the file length. Not verified: PSRAM copy and write-back on a unit.

Known limit (coordinator's choice, 2026-12-22): a board without PSRAM (.76, OTGW32) keeps the old rule. A file is copied only while the largest internal block is at least 8192 B plus the file length. Below that a filesystem update loses /sat_tune.json, /sat_tune_steps.json, /dallas_labels.ini, /sat_markers.json, /sat_pwm_state.json, /reboot_count.txt and /reboot_log.txt; /sat_pid_state.json too when no room temperature was seen yet. These come back from RAM when SAT had loaded its state before the update: preset, PID, energy, energy estimate and HCR (satPersistAllToFs, SATcontrol.ino:4428). Settings and the OpenTherm profiles come back from RAM as well.

Correction to the finding above: reboot_log.txt and the other names there follow from the code; the bench reported only /sat_tune_steps.json and reboot_count.txt.

Cause shown on hardware (bench-tester, .63, beta.721+7f05264, 2026-12-22, ledger line 05:46): filesystem-only OTA with telnet at a largest block of 7668 B. Every KEEP_LIST file was logged 'not kept: low heap (largest block 7668)', 'kept 0 bytes'. Lost: /sat_tune_steps.json (a dummy, 404 after), /reboot_log.txt (1149 to 93 B), boot count 12 to 1. Settings came back, settings diff empty, no crash log. Files: OTGW-field-data/bench-63/b2/rep3508.out and rep_telnet.raw. This is the red run on a unit; the green run is asked for the build that holds the PSRAM-first fix.

The fix is on lane/build-b2b as 5b7e651a0 (beta.722), local. The hash 7b16dae28 in earlier notes is the same code without the new helper comment and the CHANGELOG line.

2026-12-25 otgw-docs, evidence opened and read back. #1: on an Original OTGW with S3 module, build ledger lines of 2026-12-22 07:40 (a tuner step in simulation; REST and MQTT gave the same count, run and history) and 07:42 (a history of three steps was the same after a restart). The ring of 16, the run counter and the sign: tests/test_sat_tune_step_history_3508.py, 23 of 23 in the full test run on 240132f1c, the code of 2.0.0-beta.883 (OTGW-field-data/_evidence/cand-883/result.txt). Limits: MQTT gives time, old and new per step, and the size and sign follow from old and new; REST also gives the size. Writing the file after a real, not simulated, step is shown by the host test only.
<!-- SECTION:NOTES:END -->
