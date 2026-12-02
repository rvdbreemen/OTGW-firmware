---
id: TASK-3178
title: >-
  SAT: a filesystem OTA loses the saved PWM flag (/sat_pwm_state.json not in
  KEEP_LIST), so a unit in PWM restarts silently in continuous
status: To Do
assignee: []
created_date: '2026-12-02T05:09:00Z'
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
- [ ] #1 /sat_pwm_state.json is in KEEP_LIST with maxLen 16 (content at most 9 B), placed before /reboot_count.txt; both static_asserts (:992 last entry = REBOOT_LOG_FILE_MAX, :994 sum <= KEEP_TOTAL_MAX) still compile; KEEP_TOTAL_MAX unchanged unless the sum needs it
- [ ] #2 tests/test_fs_update_keep.py EXPECTED_KEEP gains the entry: red on the current source (c1b3dca64), green on the fix; output of both runs in the notes
- [ ] #3 satRestoreControlMode narrates its result once at init in all three cases: PWM from the saved flag, continuous from the saved flag, continuous because the flag file is missing ('Restart: no saved PWM flag, continuous'); PSTR, telnet only, no String; a host test or a text test pins the three strings
- [ ] #4 python evaluate.py --quick shows no new FAIL; esp32-combo build; DRAM/flash delta in the notes
- [ ] #5 Bench (bench-tester): on a unit in PWM (control_mode pwm or a sustained overshoot), a filesystem-only OTA, then after the reboot the telnet log shows PWM restored (SATMODE from=1 to=2) and /sat_pwm_state.json still present; the same test on the old build shows continuous (red) if a unit and slot allow, else say it was not run
<!-- AC:END -->
