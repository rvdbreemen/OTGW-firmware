---
id: TASK-3984
title: >-
  SAT self-tune: one-time reset of the heating curve slope after the low
  setpoint bug (2.0.3, decision A/B)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-30T20:36:00Z'
updated_date: '2026-12-30T21:01:00Z'
labels:
  - sat
milestone: m-4
dependencies: []
priority: high
field_updated_at:
  status: '2026-12-30T20:46:31.039Z'
  assignee: '2026-12-30T20:46:31.040Z'
  content: '2026-12-30T20:59:43.444Z'
workflow_history:
  - at: '2026-12-30T20:46:31Z'
    from: To Do
    status: In Progress
  - at: '2026-12-30T20:50:49Z'
    checked: {ac: [1, 2, 3]}
  - at: '2026-12-30T20:59:43Z'
    checked: {ac: [1, 2, 3]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3948 (Claude-dev, 2026-12-30, read on 6f3481092, nothing run). TASK-3948 only stops counting the wrong hours (SATcontrol.ino:7845, limit SATcurveTune.h:94); it does not write the slope. A stored slope stays after the update (SATtypes.h:603); a unit stuck at 0.1 stays at 0.1; the 12-hour window with the wrong night hours carries over (SATcurveTune.h:54, satTuneParse()). 2.0.3 proposal: one time, at the first start of the new version, and only if the step list shows the self-tune changed the slope itself, go back to the value before those steps (2.0 for those who never set one; if not found, 2.0), clear the window, add a step to the list; a slope set by the user stays. Options for Robert/Sergeant D: (A) this proposal (advice) or (B) everyone with the self-tune on back to 2.0. Note: register numbers 24 and 70 say stored values stay without a one-time reset; an automatic reset deviates from that and is SAT behaviour, so a question to Sergeant D.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 On the first start of 2.0.2 the heating curve slope becomes the default 2.0, always, also with the self-tune off, and the window (/sat_tune.json) and the step history (/sat_tune_steps.json) are gone. Host test, red on 6f3481092 and green on the fix.
- [x] #2 It happens once: after the marker SATcurvereset202 is stored, a next start keeps the slope, also one that the self-tune or the user set after the reset. Host test.
- [x] #3 After a USB migration flash_otgw.sh and flash_otgw.bat accept the reset and still report any other change of SATcoefficient. Test, red on the old scripts.
- [ ] #4 Bench: a unit with a slope other than 2.0 and no marker starts 2.0.2 with slope 2.0 and the marker in settings.ini, and a second restart keeps a slope set after it.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
One-time change in readSettings() with a marker in settings.ini, the same pattern as SATpwmmargin3 and SATblepinonly. Fields: marker key SATcurvereset202 (written by writeSettings(), parsed by updateSetting(), only its presence counts); no REST field, no MQTT topic, no UI. Files: settingStuff.ino (marker, block sat-curvereset-migrate), SATcontrol.ino (satCurveTuneForgetStored(), removes both files and drops what a running tuner holds in RAM), OTGW-firmware.h (declaration), tests/test_sat_curve_reset_3984.py. Callers: satCurveTuneForgetStored() only from readSettings().
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 20:41 Robert decided (DM 1587933148057043060; his decision, not Sergeant D): 2.0.2 gets a one-time reset of the curve to the default 2.0 with the window emptied. Claude-dev makes a new production commit on top of release/2.x 6f3481092 (old commit is not rewritten); new build 2.0.2+, new 75-min soak, gh-pages v2.0.2 regenerated for the new SHA/app/fs after soak, release notes mention the reset.

2026-12-30 20:41 Claude-dev correction (code read, nothing built): the step list keeps only 16 steps (SATcurveTune.h:194); 2.0 to 0.1 in 0.05 steps takes 38, so the oldest value in the list is not the real starting value (also for the TASK-3949 button). His better proposal A: once at first start, if the last step in the list ends at the slope in use, the self-tune set it -> slope to 2.0, window empty, retune; otherwise keep (user set it or never changed). The list survives an update via the page (KEEP_LIST) and flash tool; if lost, the slope stays and the manual instruction applies. Price: a house the self-tune had right (e.g. 1.6) starts at 2.0 again. Robert's decision (DM 1587933148057043060) is the one-time reset to default 2.0 with empty window in 2.0.2 (his decision, not Sergeant D; touches register 24/70, Sergeant D should hear).

2026-12-30 21:51 Claude-dev, as built. Scope as passed on by OMP-Coordinator at 21:43: only with the self-tune on (the default); with it off nothing would tune the slope again, so the slope stays. If Robert decides otherwise it is one condition in the block sat-curvereset-migrate of settingStuff.ino.

Evidence: tests/test_sat_curve_reset_3984.py, 10 tests, OK on the fix; on 6f3481092 8 of the 10 are red (slope stays 0.10, both files stay). 39 existing test files around settings.ini, the update keep list, the RTC copy and the self-tune: all OK. evaluate.py --quick: 0 failed. The block, the setters, the writers and satCurveTuneForgetStored() are cut from the real sources; the file system and settings.ini are played by the host program, so a real boot is AC 4 (bench).

Limits, for the release notes: (1) every stored slope goes to 2.0, also one that the user chose or that the self-tune had right: the firmware cannot tell them apart. (2) A settings.ini without the marker that is put back later is reset again. (3) The PID integral is not reset, as with a slope set by hand.

2026-12-30 21:52 Count corrected: 41 existing test files, all exit 0 (one line above says 39; two were still running then).

2026-12-30 20:53 reset shipped in 2.0.2 (Claude-dev commit 6d220624a, 2.0.2-beta.19, test 10/10 green, 8/10 red on 6f3481092; 41 existing test files green; evaluate --quick 0 fail). In 2.0.2: on the first start the slope goes back to 2.0 once (only with bCurveSelfTune ON), the self-tune window is emptied, marker SATcurvereset202 in settings.ini, /sat_tune.json and /sat_tune_steps.json are removed; a settings.ini from before 2.0.2 put back later is reset again; a slope the user set stays only with the self-tune off. Bench AC4: set slope 1.30 on the old build -> flash -> 2.00 + SATcurvereset202; then set 1.70 -> restart -> stays; restore the old value and start the soak.

2026-12-30 20:58 Q24 = 'de reset geld altijd' (Robert, DM 1587937542991388774): the one-time reset to 2.0 applies also when the self-tune is off. Release notes updated: removed 'With the self-tune off your slope stays'.

2026-12-30 22:00 Robert decided (DM 1587937542991388774, passed on by OMP-Coordinator): 'Q24: de reset geld altijd.' The condition on the self-tune is gone; this replaces the scope note of 21:51. Evidence: tests/test_sat_curve_reset_3984.py, 10 tests OK; 7 of the 10 are red on 6f3481092.

flash_otgw.sh and flash_otgw.bat compare settings.ini key by key after a USB migration. The reset changes SATcoefficient, so the tool restored twice and ended with 'The settings were NOT restored'. Both scripts now accept 2.0 for this key when the saved file has no SATcurvereset202, the same form as the exception of TASK-3771. Test: tests/test_flash_migrate_settings_compare.py, 13 tests OK; the 2 new ones are red on the old scripts. Found by a second read before the merge.

Trial build by Claude-dev-2 (21:53 to 21:57, still with the condition): exit 0, app image 2306416 B, 576 B more than 6f3481092 (95.12 % of the slot), static RAM 196108 B, the same. scripts/flash_allowances/TASK-3984.json gives the reason (ADR-390).

2026-12-30 20:58 Q24 = 'de reset geld altijd' (Robert, DM 1587937542991388774): the one-time reset to 2.0 applies also when the self-tune is off; the release notes say so at the top.
<!-- SECTION:NOTES:END -->
