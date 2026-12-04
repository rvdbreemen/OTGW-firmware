---
id: TASK-3178
title: >-
  SAT: a filesystem OTA loses the saved PWM flag (/sat_pwm_state.json not in
  KEEP_LIST), so a unit in PWM restarts silently in continuous
status: Done
assignee: []
created_date: '2026-12-02T05:09:00Z'
updated_date: '2026-12-04T16:17:00Z'
labels: []
dependencies: []
priority: high
ordinal: 1212000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Field: gruijter 2026-11-29 (OTGW-field-data/gruijter/2026-11-29_beta.496-504_24h/restart_mode_11_29.txt, transcript work/x/transcript-20261128-222338-...txt lines 444744-447092). After the beta.504 app OTA the unit restored PWM (SATMODE from=1 to=2, 11:29:48). A filesystem OTA followed at 11:30:22; _restoreKept restored preset, pid, energy, estimate, hcr, tune, reboot_count and reboot_log, then '[OTA] Rebooting...' at 11:30:30.97. After that boot SAT ran continuous with no SATMODE line (first SATTICK 11:31:41 mode=1). Cause (read, origin/dev c1b3dca64): /sat_pwm_state.json (SATcontrol.ino:4089, written by satSavePwmEnabled :4109-4117, content {"pwm":0|1}, 9 B) is not in KEEP_LIST (OTGW-ModUpdateServer-esp32.h:974-986). Without the file satRestoreControlMode (SATcontrol.ino:4125-4129) writes CONTINUOUS directly (:4127) and never calls the logging satSetControlMode, so the change is silent. The only writers of eControlMode are :1804 (logged), :4127, :6403 and :8326. Not verified: the second boot's own lines (telnet gap 11:30:31-11:31:41). This is a persistence bug against entry 121 (PWM enabled before a restart comes back, as thermo-nova pwm.restore()); no SAT behaviour change and no Sergeant D question. ADR: none needed. ADR-233 (Accepted, immutable) governs the RTC snapshot of settings.ini, reboot counter and reboot log; KEEP_LIST membership is the existing heap-copy pattern (TASK-1266/1286; ADR-310 added /sat_advice7d.json the same way). Budget: maxima sum 12620 B, KEEP_TOTAL_MAX 12800 (:990): a 16 B entry gives 12636, so no cap change; the static_assert at :992 needs reboot_log.txt to stay the LAST entry, so the new entry goes before /reboot_count.txt.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 /sat_pwm_state.json is in KEEP_LIST with maxLen 16 (content at most 9 B), placed before /reboot_count.txt; both static_asserts (:992 last entry = REBOOT_LOG_FILE_MAX, :994 sum <= KEEP_TOTAL_MAX) still compile; KEEP_TOTAL_MAX unchanged unless the sum needs it
- [x] #2 tests/test_fs_update_keep.py EXPECTED_KEEP gains the entry: red on the current source (c1b3dca64), green on the fix; output of both runs in the notes
- [x] #3 satRestoreControlMode narrates its result once at init in all three cases: PWM from the saved flag, continuous from the saved flag, continuous because the flag file is missing ('Restart: no saved PWM flag, continuous'); PSTR, telnet only, no String; a host test or a text test pins the three strings
- [x] #4 python evaluate.py --quick shows no new FAIL; esp32-combo build; DRAM/flash delta in the notes
- [x] #5 Bench (bench-tester): on a unit in PWM (control_mode pwm or a sustained overshoot), a filesystem-only OTA, then after the reboot the telnet log shows PWM restored (SATMODE from=1 to=2) and /sat_pwm_state.json still present; the same test on the old build shows continuous (red) if a unit and slot allow, else say it was not run
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
PLAN 12:3x (otgw-dev, coordinator order 12:30, no plan wait): fresh lane from origin/dev b75b7225d; the old rescued commit 26f2c6ea9 (lane/task-3178-pwm-keep, 435 behind) is the source, redone without its banner churn. (1) KEEP_LIST gets {/sat_pwm_state.json, 16} before /reboot_count.txt (reboot_log stays last); sum 12892 <= KEEP_TOTAL_MAX 13056, no cap change. (2) satRestoreControlMode narrates the three starts once (telnet only, PSTR). Nothing saved or restored differently: what is saved and when is untouched. READ FIRST: TASK-3195 (upload guard + mkdir in FSexplorer/settingStuff; does not touch KEEP_LIST, no overlap); ADR-305 line 314: entry 121 (flag is restored) and 462 (only the flag returns, phase starts fresh) are not overturned, keeping the file agrees with both. Tests: tests/test_fs_update_keep.py EXPECTED_KEEP (real KEEP_LIST parsed), tests/test_sat_pwm_restore_narration_3178.py (real satPwmFlag block + satRestoreControlMode), red on old source, green on fix. Then evaluate --quick, bump, commit, build esp32-combo (commit charge < 82 %), bench request, no push before bench OK and slot.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Bench-tester 12:51 (AC5 ticked): .76 OTGW32, synthetic seed {"pwm":1} (unit not in real PWM). RED on 527+6dbfc28: file 200 before, 404 after fs-only OTA. GREEN on 538+5321237: file byte-equal (sha bc00a46d...), telnet '[OTA] Restoring /sat_pwm_state.json (9 bytes): OK', 'SATMODE from=1 to=2', 'Restart: saved PWM flag, PWM resumed'; settings diff none. Side checks: flag off -> 'Restart: saved PWM flag off, continuous'; no file -> 'Restart: no saved PWM flag, continuous'. Not verified: real PWM with a flame, RED build is 527 not the parent commit. Evidence: OTGW-field-data/bench-76/2026-12-04_task3178_538_5321237/, ledger _builds/2.0.0-beta.538.md.

EVIDENCE 12:5x (otgw-dev): AC1/AC2 tests/test_fs_update_keep.py red on the unchanged source (1 failure), green 38 OK; KEEP_LIST sum 12892 <= KEEP_TOTAL_MAX 13056, both static_asserts compiled in the esp32-combo build. AC3 tests/test_sat_pwm_restore_narration_3178.py compiles the real satPwmFlag block and satRestoreControlMode(): red 3 failures on the old SATcontrol.ino (OTGW-field-data/_comms/red_3178_narration.txt), green 3 OK; the three strings are PSTR, satNarrate_P (telnet only). AC4 evaluate --quick 0 failed (_comms/eval_3178.txt); esp32-combo build 12:31-12:40 SUCCESS, 4x ESP32S3 image (_comms/build_3178.log); size delta against the beta.537 release build c5e74c0 (nearest reference, not the parent): DRAM 142108 -> 142116 B (+8, the new bool), flash 2285823 -> 2285775 B (-48, other commits in between).

Follow-up 2026-12-04 (lane/task-3178-fix): the TASK-3178 change left five host tests red on origin/dev e7e08a63e. Fixed, tests and flash tools only, no src/: /sat_pwm_state.json added to MIGRATE_KEEP_FILES in flash_otgw.bat and flash_otgw.sh (test_migrate_keep_list); _sat_pwmFileFound stub in test_sat_slave_lowload (also fixes test_sat_lowload_contract); mutant target now '  if (pwm) satSetControlMode(SAT_MODE_PWM);' in test_sat_restart_quiet and test_sat_loop_integration. Evidence: the five files PASS (7+12+21+26+35 tests); full python scripts/run_tests.py: files 490 passed 488 failed 0 timeout 0 skipped 2. Not verified: flash_otgw.sh end to end.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
TASK-3178: /sat_pwm_state.json (16 B) is in KEEP_LIST (sum 12892 of 13056), so a filesystem OTA keeps the saved PWM flag; satRestoreControlMode narrates the three starts once. What is saved and when is unchanged; ADR-305 line 314: entries 121 and 462 not overturned. EVIDENCE per AC: AC1/AC2 test_fs_update_keep red 1 failure on old source, green 38 OK; AC3 narration test red 3 / green 3 on the real block; AC4 evaluate --quick 0 failed, esp32-combo build SUCCESS, DRAM +8 B, flash -48 B vs beta.537; AC5 bench .76 (bench-tester 12:53, 538+5321237): RED on 527+6dbfc28 (fs-only OTA: file 200 -> 404), GREEN on 538 (file byte-equal, '[OTA] Restoring /sat_pwm_state.json (9 bytes): OK', SATMODE from=1 to=2, 'Restart: saved PWM flag, PWM resumed', settings identical), the other two start strings seen. LIMITS (NOT verified): the seed is SYNTHETIC {"pwm":1} (.76 has no PIC, SAT not controlling, so no real PWM with a flame); the RED build is 527, not the parent of the fix; no soak; the USB --migrate path is not covered (TASK-3195). Evidence: OTGW-field-data/bench-76/2026-12-04_task3178_538_5321237/, ledger _builds/2.0.0-beta.538.md.
<!-- SECTION:FINAL_SUMMARY:END -->
