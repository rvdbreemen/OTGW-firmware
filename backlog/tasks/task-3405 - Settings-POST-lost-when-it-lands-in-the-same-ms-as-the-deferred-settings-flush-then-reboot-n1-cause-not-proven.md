---
id: TASK-3405
title: >-
  Settings POST lost when it lands in the same ms as the deferred settings
  flush, then reboot (n=1, cause not proven)
status: To Do
assignee: []
created_date: '2026-12-11T10:15:10Z'
updated_date: '2026-12-11T10:17:42Z'
labels:
  - settings
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1339000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Evidence n=1 from the bench ledger of build 2.0.0-beta.601+a8883b7: a POST of satweatherenable=true landed in the same millisecond as a deferred settings flush that was already running; /ReBoot followed 5 s later; after the boot the setting was false. The earlier POST in the same sequence survived. Whether this case was the race below is not proven.

Code reading by the architect at origin/dev f5c7a8cd6; the cited lines were opened by otgw-docs at e21f1c9fc (the three files are identical between the two commits). flushSettings() returns at once when settingsDirty is false (settingStuff.ino:99), calls writeSettings(false) and clears the flag only after that write succeeded (settingStuff.ino:101-103). settingsDirty is a plain static bool (settingStuff.ino:24). updateSetting() sets it and restarts the flush timer (settingStuff.ino:1586-1587). The REST settings handler does not flush synchronously because the write takes 30 to 80 ms of LittleFS work (comment at restAPI.ino:5058-5059). doRestart() flushes once before the reset (helperStuff.ino:1000). pendingSideEffects is a plain static uint8_t (settingStuff.ino:25), read in the side-effects block (settingStuff.ino:109-130) and cleared at :130.

HYPOTHESIS (architect, from reading): a POST that lands while writeSettings() is running changes the value in RAM and sets settingsDirty, then the flush clears the flag after its write; the 2 s timer flush and the flush in doRestart() then both skip, so the new value reaches no file and the reboot reads the old one, without a trace. The same pattern applies to pendingSideEffects. Not known without a run: that the n=1 case was this race (the same millisecond fits), on which tasks updateSetting() and flushSettings() run (the architect reads updateSetting() on the async_tcp task and flushSettings() on the loop task; otgw-docs did not open the task assignment), the core pinning, and whether the weather setting was already serialised.

Fix shape (architect, not decided): settingsDirty as std::atomic<bool>; flush takes it with exchange(false) before the write and sets it back to true when writeSettings fails; pendingSideEffects taken with exchange(0). Cost: at most one extra flash write. Wider fix, not now: run updateSetting() on the loop task through a ring like ADR-242 (also removes torn strings), probably its own ADR.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test that calls the REAL flushSettings() from the real source (not a copy) and sets a setting from inside writeSettings(): red on the code of today, green on the fix, and it goes red again on a mutant that restores the clear-after-write order. Old-code run and fixed-code run both quoted.
- [ ] #2 Fix with its own prerelease bump from bin/bump-prerelease.sh, python evaluate.py --quick with no new FAIL, the tests folder green, and an esp32-combo build through build.bat or build.sh.
- [ ] #3 Bench run by the bench-tester on the final binary, through the coordinator: POST during a running flush, then /ReBoot, and the value survives; also on the old binary if the loss can be reproduced there (if not, say so).
- [ ] #4 Every other writer and reader of settingsDirty and pendingSideEffects listed with file:line (grep, opened), each marked safe or covered by the fix.
- [ ] #5 The wider fix (updateSetting() on the loop task through a ring like ADR-242) recorded as a follow-up decision with the architect, not built here.
<!-- AC:END -->
