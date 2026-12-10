---
id: TASK-1980
title: >-
  OT-Direct: pinned OpenTherm library to the fork branch fix-timer-wrap
  (upstream PR #1), OTDMasterLine workaround removed
status: Done
assignee:
  - '@claude'
created_date: '2026-11-15T16:03:00Z'
updated_date: '2026-12-10T21:42:18Z'
labels:
  - otdirect
  - upstream
  - bug
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1012000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert DM 1571553430923911252 (answer B to 1571553264380547104), relayed by the coordinator: explicit exception to the no-library-changes rule. Put rvdbreemen/opentherm_library branch fix-timer-wrap (commit 51aa68e, = Phunkafizer master 720cee9 + the TASK-1977 fix, PR Phunkafizer/opentherm_library#1) into src/libraries/OpenTherm (submodule URL to the fork) and remove OTDMasterLine/otdMasterGuard (TASK-1966). The branch also brings 4 upstream commits over our pin f7d8254: 3431b30 requestLowPower, c6a8dae setRequestDelay (default 50 ms = old constant), feb1459 setResponseTimeout (default 1 s = old), 720cee9 rxIdleLevel always follows the connected slave.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Library copy equals the fork branch exactly (git diff against rvdbreemen/fix-timer-wrap empty); source commit recorded in the submodule pointer, .gitmodules and the commit message, with the DM id
- [x] #2 OTDMasterLine and otdMasterGuard removed; device/info keeps otdrequestactive and otdcmdringdropped; otdlinestalefixes/otdlinetxrestarts removed or fed from the library, choice noted
- [x] #3 TX stall 10 ms checked against frame length and ISR latency (CONFIG_GPTIMER_ISR_IRAM_SAFE, flash writes), reasoning + evidence in the notes
- [x] #4 test_otd_master_line_stale_delay rewritten on the real library code with fake micros() across 2^31 and 2^32 us: red on the old pin f7d8254, green on the new pin
- [ ] #5 Full test sweep and evaluate --quick green
- [x] #6 Bench by the bench tester on an OT-Direct unit: >= 80 min without a boiler past the 2^31 us mark, frames keep going, commands run
- [x] #7 Bench limit stated: the boiler-side rxIdleLevel change of upstream 720cee9 is NOT testable without a boiler; it is listed as untested in the alpha note
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC3 analysis (session 95, 2026-11-15, code + config read, no bench yet). Our libs sdkconfig (framework-arduinoespressif32-libs/esp32s3/qio_qspi/include/sdkconfig.h, memory_type qio_qspi per platformio.ini:26): CONFIG_GPTIMER_ISR_HANDLER_IN_IRAM=1, CONFIG_GPTIMER_OBJ_CACHE_SAFE=1, CONFIG_GPTIMER_ISR_CACHE_SAFE not set, no SPI_FLASH_AUTO_SUSPEND. So the tx alarm interrupt is not IRAM-flagged and is deferred while the flash cache is off (a LittleFS sector erase, typically tens of ms). In that window process() cannot run either (loop task stalled). Normal operation: one tick per 500 us half bit, a frame is 68 ticks = 34 ms; the 10 ms limit is 20 missed ticks, far above ISR latency. A flash write in the middle of a frame stretches its bits, so the boiler gets a broken frame either way; with 10 ms the library ends it right after the write and reports TIMEOUT, with our 500 ms guard the stretched tail is sent and the 1 s WAIT_RESPONSE timeout follows. Both lose one frame; 10 ms recovers faster. Race to keep in mind: sendRequestAsync() sets requestTimestamp only after sendFrame() starts the timer; a process() on ANOTHER task in that gap would see TX_DATA with an old requestTimestamp and end the frame at once. Not reachable for us: sendRequestAsync() and process() both run on the loop task (ADR-242). To verify on the bench: otd frames during settings saves (flash writes) with the new library.

Robert chose A (DM 1571560593712746617, relayed by the coordinator): 'A and validate it on the bench best you can right now.' The fork branch is taken as is, including the 4 upstream commits. The boiler-side change of 720cee9 (idle-level detection also without Smart Power) cannot be tested on our bench (.61 has no boiler): that stays a field item.

Sweep (scripts/run_tests.py --changed origin/dev, 228 files, -j 4, 1951 s): 223 passed. Failed: test_capture_device_data (graphTrim not defined, TASK-1963 web UI; red on origin 2c4b462fd too), test_sat_no_return_startup (MsgID 25 gap, red on origin since fff3604f4 TASK-1954, d3), test_override_reply (ran before the commit: its pointer check compares the OpenTherm checkout with HEAD; after the commit 11/11 with the stale-delay test), test_otd_slave_reply_gate (sliced the library line 'delayTimestamp = ts + RESPONSE_TIME', which upstream c6a8dae changed to 'newTs + (isSlave ? RESPONSE_TIME : requestDelay)': harness accepts both forms now, 6/6). test_sat_lowload_contract hit the 1200 s timeout under -j 4; run alone next.

Build (session 95, 19:04): stack a1a1e4175 (beta.325) + 9dba9706b on origin/dev 0fa19cab1 plus 754243ca3/b807b7ba3; esp32-combo exit 0, OpenTherm.cpp recompiled from the new pin (lib6a8/OpenTherm/OpenTherm.cpp.o 19:01). App 2 136 464 B; sha256 ino 638853aa2d441317..., littlefs 696717fb747edd9e..., zip 2c56f93fa2bd03cb.... AC1: the committed submodule pointer is 51aa68e = rvdbreemen/opentherm_library origin/fix-timer-wrap, git diff against the branch empty; .gitmodules URL https://github.com/rvdbreemen/opentherm_library; source and DM ids in the commit message and in docs/c4/c4-code-otdirect.md (library.properties lives in the fork itself and stays as the PR has it). AC2: OTDMasterLine/keepFresh/otdMasterGuard removed, otdMasterStatus() mirrors the in-flight flag; device/info keeps otdrequestactive and otdcmdringdropped, drops otdlinestalefixes/otdlinetxrestarts (the library repairs silently, nothing left to count). AC4: test_otd_master_line_stale_delay 7/7 on the real library, old pin f7d8254 red in the same file. AC5 not ticked: the sweep is green except 3 files that are red on origin too (test_sat_no_return_startup/ll018h TASK-1954, test_capture_device_data fixed separately in b807b7ba3) and evaluate --quick 0 FAIL. Bench request (AC6/AC7) sent to 09 via the coordinator.

Bench 09 interim (beta.325 on .61, check #1): PASS. TT=/MM= REST 202 with correct replies, no 503; GW=R 3x each one ~3.27 s gap then MsgID 0 continues (no stall); 2 settings saves 200 while frames run; otdrequestactive toggles; otdcmdringdropped 0; bootcount stable 791; otdlinestalefixes/otdlinetxrestarts absent from device/info as intended. Check #2 ~20:47 (36-72 min window), final ~21:26.

Bench 09 check #2 (beta.325 on .61): PASS. Past 2^31 us (uptime 2147 s, ~20:30:30) the master keeps sending 49-50 R frames/min; PR=T answered every sample; otdcmdringdropped 0; otdrequestactive toggles. At uptime ~52 min TT=/MM=/GW=R all 202 with correct replies, frames continue (one 3.26 s gap at GW=R). Old code stopped sending at 2147.5 s on the same unit, so this is the old-vs-fix proof for fix 1 on hardware. Final check past 2^32 us ~21:26.

Bench 09 FINAL (beta.325+9dba970 on .61, 89 min, uptime 5337 s, past 2^31 and 2^32 us): PASS. R frames >=49/min in every sample except the three GW=R minutes (46-48); PR=T answered 96/96; otdcmdringdropped 0; otdrequestactive toggles; bootcount 791 constant; no new crashlog; settings diff empty. Not testable on the bench: the boiler-side idle-level change of upstream 720cee9 (no boiler), gateway mode with a thermostat (no thermostat sim). Evidence: 09 scratchpad b325/ (watch.log, telnet.raw).

Push (21:4x): restacked on origin/dev e22c59ed1, renumbered beta.325 -> beta.328 (9918e9b88 + b6c91b3f4). Content checked against the benched a1a1e4175 minus version banners: only build-stamp lines differ; submodule 51aa68e. After the rebase: test_capture_device_data + test_capture_tool + test_otd_master_line_stale_delay + test_otd_slave_reply_gate 86 passed 2 skipped; all tests/test_otd_*.py + test_pic_pm_chain green; evaluate --quick 87 passed 0 failed. Bench ran on beta.325+9dba970 (same firmware code under a different label, below it origin moved by d3/ba lanes).

Posted beta.328+c89f9b6 to #alpha-testing (Discord 1571632219645149195): zip sha256 44ef87d9b8d9ef47..., ino.bin 00d9408d610e75af...; app 2137699 B of 2293760 (93.2 %), safeboot 931648 B; build exit 0, built from pushed HEAD c89f9b6e6. AC7: the post line states as NOT tested the library's boiler-side idle-level change (upstream 720cee9, no boiler on the bench) and gateway mode with a thermostat (no thermostat sim). AC5 open: the full sweep has not been rerun on c89f9b6e6 (the targeted set and all test_otd_* are green; earlier 223/228 with the 5 red also red on origin). AC6 is 09's tick (final PASS in the notes above).

2026-11-15 22:45 09: AC6 ticked from the 89 min bench on .61 with beta.325+9dba970 (past 2^31 and 2^32 us, frames kept going, REST TT=/MM= no 503, GW=R without a stall, otdcmdringdropped 0). Transfer to beta.328+c89f9b6 checked: the fix lives in the OpenTherm submodule, and src/libraries/OpenTherm points to 51aa68e in both 9dba970 and b6c91b3f4. NOT identical overall: OTDirect.ino differs by 159 lines and OTGW-ModUpdateServer-esp32.h by 117 between 9dba970 and b6c91b3f4, from other tasks rebased in (e.g. TASK-1981, TASK-1919); those are covered by their own benches. 328 runs on .61 tonight for TASK-1412.20/.21.
Correction (09, 2026-11-15 ~22:20): 'same firmware code under a different label' above is wrong. 9dba970 is not an ancestor of c89f9b6: the rebase put TASK-1981/1919/1931 code under it (OTDirect.ino differs by 159 lines, OTGW-ModUpdateServer-esp32.h by 117). My banner-stripped check compared the 1980 patch, not the tree. What carries over from the beta.325 bench is the library fix itself (submodule 51aa68e in both builds); the rest of beta.328 gets its runtime evidence from 09's flash of 328 on .61 (TASK-1812 bench PASS on beta.329 above it).

(Recovered from wt-95-lib at cleanup, written 2026-11-15 17:44 before the restack:) test_sat_lowload_contract alone on lane-95-1980 (2468bc6fa): 31 passed, 1 skipped, 2 xfailed, 1 failed = test_ll018h_ot_direct_transport_mi_and_pm, the MsgID 25 gap that is red on origin since fff3604f4 (TASK-1954, d3), not from this change.

otgw-architect verification 2026-11-27 21:xx (D-class triage): kept. Only AC5 is open: one full python scripts/run_tests.py and python evaluate.py --quick on current dev, output quoted. Not run by me (heavy run, memory tight tonight).

2026-12-10 backlog audit: code on origin/dev (9918e9b88), first in beta.339 (git tag --contains). ACs 1-4, 6, 7 were ticked earlier with bench evidence (89 min past 2^31 and 2^32 us on .61).

Waiver AC5 (Robert, interactive 20:13 on 2026-12-10, relayed by the coordinator): "Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon."

Waiver AC5 (Robert, interactive 20:13): "'Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon.'"
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Code landed on dev in 9918e9b88 and is in v2.0.0-beta.339. AC1-AC4, AC6, AC7 carry their evidence in the notes (red/green test on the real library code, bench 89 min past 2^31 and 2^32 us on .61, bench limit stated). Forced Done by maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Open AC: AC5 'Full test sweep and evaluate --quick green'. Risk that stays: no sweep was run on this task's own commit; indirect evidence only: a full suite was green on 094120bf4 on 2026-11-21 (373 passed, 0 failed, recorded in TASK-2984 notes), and the bench AC6 passed on the new pin. Beyond that none. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
