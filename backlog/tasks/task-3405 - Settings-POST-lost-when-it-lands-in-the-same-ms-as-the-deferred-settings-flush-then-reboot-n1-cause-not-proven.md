---
id: TASK-3405
title: >-
  Settings POST lost when it lands in the same ms as the deferred settings
  flush, then reboot (n=1, cause not proven)
status: To Do
assignee: []
created_date: '2026-12-11T10:15:10Z'
updated_date: '2026-12-11T10:19:33Z'
labels:
  - settings
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1339000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Evidence n=1 from the bench ledger of build 2.0.0-beta.601+a8883b7: a POST of satweatherenable=true landed in the same millisecond as a deferred settings flush that was already running; /ReBoot followed 5 s later; after the boot the setting was false. The earlier POST in the same sequence survived. Whether this case was the race of defect 1 is not proven.

Code reading by the architect at origin/dev f5c7a8cd6 and a second reading of the writers; every line cited here was opened by otgw-docs at e21f1c9fc (the settings files are identical between the two commits).

DEFECT 1, lost update (architect's hypothesis from reading, not reproduced). flushSettings() returns at once when settingsDirty is false (settingStuff.ino:99), calls writeSettings(false) and clears the flag only after the write succeeded (settingStuff.ino:101-103). settingsDirty is a plain static bool (settingStuff.ino:24). updateSetting() sets it and restarts the flush timer (settingStuff.ino:1586-1587). The REST settings handler does not flush synchronously because the write takes 30 to 80 ms of LittleFS work (restAPI.ino:5058-5059, the TASK-564 rule, restAPI.ino:5062-5068: the 2 s debounce flushes). doRestart() flushes once before the reset (helperStuff.ino:1000). A POST that lands while writeSettings() runs changes RAM and sets the flag, then the flush clears the flag after its write: the 2 s timer flush and the flush in doRestart() both skip, the new value reaches no file and the reboot reads the old one, without a trace. pendingSideEffects has the same pattern: a plain static uint8_t (settingStuff.ino:25), read in the side-effects block (settingStuff.ino:109-130, cleared at :130), snapshotted at settingStuff.ino:964 and restored with a plain store at settingStuff.ino:1571.

DEFECT 2, concurrent writeSettings() (found by the architect's writer list, cites opened by otgw-docs). The REST BLE-roster handler calls writeSettings(false) directly at restAPI.ino:1351 and :1368; it runs on the async_tcp task (architect's reading). The 2 s flush and several direct writes (OTDirect.ino:4331 and :4342, OTGW-Core.ino:6736, SATcontrol.ino:3310, MQTTstuff.ino:4405 and :4484) run on the loop task (architect's reading, task assignment not opened by otgw-docs). writeSettings() opens one shared temp file with 'w' (settingStuff.ino:329), uses the shared cMsg scratch (settingStuff.ino:269) and a static separator flag (settingStuff.ino:253-258), protected only by 'no yield() between calls' (settingStuff.ino:255 and :269), which holds on one task only. Two writers on two tasks can interleave and leave a mixed or corrupt settings.ini, not only one lost value. The two direct calls also contradict the TASK-564 rule in the settings POST handler (restAPI.ino:5062-5068). A grep by otgw-docs for writeSettings( finds more callers than these (OTGW-firmware.ino:438 and :506, settingStuff.ino:179 and :652, OTGW-ModUpdateServer-esp32.h:890); they were not opened here and belong in the architect's audit list. Boot-only writers need no change (architect).

Not known without a run: that the n=1 bench case was defect 1, on which task each writer runs, the core pinning, and whether the weather setting was already serialised.

Fix scope (architect, accepted by the coordinator as the minimum, not decided by Robert): settingsDirty as std::atomic<bool>, flush takes it with exchange(false) before the write and sets it back to true when writeSettings fails; pendingSideEffects atomic (fetch_or, exchange(0)) with the snapshot and restore at :964 and :1571 reworked; remove the two direct writeSettings(false) calls at restAPI.ino:1351 and :1368 (updateSetting already arms the flush; a mutex around writeSettings is the heavier alternative). Cost: at most one extra flash write. Not now: running updateSetting() on the loop task through a ring like ADR-242 (also removes torn strings), probably its own ADR; recorded as a follow-up decision.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test that calls the REAL flushSettings() from the real source (not a copy) and sets a setting from inside writeSettings(): red on the code of today, green on the fix, and it goes red again on a mutant that restores the clear-after-write order. Old-code run and fixed-code run both quoted.
- [ ] #2 Fix with its own prerelease bump from bin/bump-prerelease.sh, python evaluate.py --quick with no new FAIL, the tests folder green, and an esp32-combo build through build.bat or build.sh.
- [ ] #3 Bench run by the bench-tester on the final binary, through the coordinator: POST during a running flush, then /ReBoot, and the value survives; also on the old binary if the loss can be reproduced there (if not, say so).
- [ ] #4 Every other writer and reader of settingsDirty and pendingSideEffects listed with file:line (grep, opened), each marked safe or covered by the fix.
- [ ] #5 The wider fix (updateSetting() on the loop task through a ring like ADR-242) recorded as a follow-up decision with the architect, not built here.
- [ ] #6 A test or gate that goes red on the two direct writeSettings(false) calls at restAPI.ino:1351 and :1368 (writes on the async_tcp task) and green after they are removed. It calls or inspects the real code, not a copy; the red run on today code and the green run on the fix are both quoted.
- [ ] #7 The architect's complete writer list (loop task, async_tcp task, boot only) for settingsDirty, pendingSideEffects and writeSettings() attached in the task notes as the audit, with file:line and the task each runs on; the callers found by otgw-docs grep (OTGW-firmware.ino:438 and :506, settingStuff.ino:179 and :652, OTGW-ModUpdateServer-esp32.h:890) are in it.
<!-- AC:END -->
