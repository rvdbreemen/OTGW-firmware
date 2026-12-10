---
id: TASK-3168
title: >-
  Task watchdog on beta.474 (gruijter 28 Nov 20:49): GET /api/v2/device/crashlog
  reads /reboot_log.txt on the async_tcp task, cross-core flash stall starves
  loopTask (TASK-1865/1899 family, indirect LittleFS call escapes the gate)
status: Done
assignee:
  - '@claude'
created_date: '2026-11-28T21:29:00Z'
updated_date: '2026-12-10T21:43:36Z'
labels:
  - bug
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1203000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Core dump from gruijter's 24 h capture on beta.474+7d20639 (elf bd350a4f1d6ef175 verified against the image app_elf_sha256): panic = Task watchdog, loopTask (CPU 1) not resetting; the dumping task async_tcp was in spi_flash_disable_interrupts_caches_and_other_cpu (cache_utils.c:176) <- esp_flash_read <- lfs_stat <- VFSImpl::open /reboot_log.txt <- readLatestCrashLog (helperStuff.ino) <- sendDeviceCrashLog (restAPI.ino) <- GET /api/v2/device/crashlog, a route the capture tool polls; loopTask was in MqttClient::loop, ipc0/ipc1 idle. Same shape as TASK-1865 (health) and TASK-1899 (simulate, device/info) fixed by moving file work off async_tcp, but the TASK-1899 gate tests/test_rest_no_littlefs_on_async_tcp.py only counts LittleFS.* calls written inside restAPI.ino, so the call through readLatestCrashLog (also used by diagRecorderStuff) escapes. Not fixed in beta.496/503 (no change to sendDeviceCrashLog / readLatestCrashLog between 7d20639 and a45fb2112). Note: _comms/gruijter_474_async_tcp_twdt_2026-11-28.md. Candidate fix (not decided): the loop task reads the latest crash-log pair once at boot and after a reboot-log write and caches summary/details in RAM, the handler only serves the cache; extend the gate to follow calls into helper functions that touch LittleFS.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Reproduction or a host test that fails on the old code: a REST crashlog request does no LittleFS access on async_tcp (red on 7d20639, green on the fix)
- [x] #2 The TASK-1899 gate also catches a LittleFS call reached through a helper from a REST handler (red on the old code, green on the fix)
- [ ] #3 Bench-tester: poll /api/v2/device/crashlog every 5 s for 1 h on .76 and .63: NO REGRESSION check only (no TWDT, bootcount constant). It is not proof of the fix: the field rate was 1 TWDT in about 23 h at a 30 s poll (about 2,880 requests), the proof is the host test and the extended gate, red on 7d20639 and green on the fix
- [ ] #4 The wording of the fix and the task summary says: exposure REDUCED (a frequently polled async_tcp flash read is removed), not 'TWDT fixed': the stall inside spi_flash_disable_interrupts_caches_and_other_cpu stays and why ipc0/ipc1 did not run is UNKNOWN; match the wording of TASK-1865/1899
- [x] #5 Residual named with its own follow-up task: static GET /reboot_log.txt, /crashlog.log and /api/v2/device/coredump are flash reads on async_tcp too (file response via the web-file gate: it limits admission, not the task); capture tool every 30 s, bench-tester probes every 5 min
- [x] #6 The gate (tests/test_rest_no_littlefs_on_async_tcp.py) also counts flash WRITES reached from REST handlers through helpers (doRestart/updateRebootLog paths); the cache refresh runs on the loop task, never inside a REST path
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-28 otgw-dev PLAN (coordinator decision 22:36: firmware fix AFTER beta.503, no fix in 503; known-issue line by docs). Cause chain verified by core dump decode (elf bd350a4f1d6ef175 = 7d20639): see _comms/gruijter_474_async_tcp_twdt_2026-11-28.md. UNKNOWN and not claimed: why ipc0/ipc1 did not run. FIX: (1) static RAM cache of the latest crash-log pair (summary[160] + details[REBOOT_LOG_LINE_MAX], ADR-053 static buffers, no heap), filled by the LOOP task by one function (refreshCrashLogCache) at boot after the reboot log is written and after every reboot-log write; sendDeviceCrashLog only copies the cache (generation counter or short platform mutex so the async_tcp reader never sees a half-written pair; never a flash op). (2) readLatestCrashLog keeps its flash read for loop-context callers only; check every caller (restAPI.ino sendDeviceCrashLog, diagRecorderStuff.ino:84) and name the task each runs on. (3) GATE: extend tests/test_rest_no_littlefs_on_async_tcp.py to follow calls from restAPI.ino handlers into helper functions defined in other .ino/.h files (name-based call graph, 2 levels) and fail when one reaches LittleFS.* / File ops; allowlist with a follow-up task per entry; red on 7d20639 (sendDeviceCrashLog -> readLatestCrashLog), green after. (4) TEST of the real chain, not a re-implementation: host test that compiles the REAL refreshCrashLogCache + cache-copy handler body with a fake LittleFS that records which fake task (loop vs async_tcp) calls it; assert 0 FS calls from the handler path; red on old code where the handler calls the helper directly. (5) BENCH (bench-tester): poll /api/v2/device/crashlog every 5 s for 1 h on .76 and .63, no TWDT, bootcount constant; plus a reboot test: after a forced restart the cache shows the new reboot record. Not in scope: the static GET /reboot_log.txt (file response, served by the web-file gate). Review: an advisor/second-reader pass on this plan before code. RISKS: stale cache after a filesystem reset or filesystem OTA (refresh after both); first request before the cache is filled returns available=false (same as today when the FS is not mounted).

2026-11-28 second-reader (advisor) pass on the plan, accepted: bench AC reworded to no-regression (field rate vs bench volume), wording 'exposure reduced' not 'fixed', static-file path named as a residual with a follow-up, gate counts writes through helpers, cache cost = 160 B summary + REBOOT_LOG_LINE_MAX 240 B = 400 B static DRAM (tell the coordinator next to the flip's +2,376 B). Still UNKNOWN: why ipc did not run; the 20:44:38 reboot-log time. Beta.503 takes no firmware fix (coordinator 22:36).

2026-11-29 otgw-dev implementation (lane lane/crashlog-3168 on origin/dev 5b97013ea, host only, NO build, not pushed): helperStuff.ino crashLogCacheRefresh/Get/FileChanged/Loop = RAM pair (160 + REBOOT_LOG_LINE_MAX 240 = 400 B static DRAM) with a seqlock; the loop task fills it in setup() right after updateRebootLog() and refreshes it when the file manager deleted or uploaded /reboot_log.txt (FSexplorer.ino x3, same pattern as satMarkersFileChanged); sendDeviceCrashLog (restAPI.ino) only copies the cache. Evidence: tests/test_crashlog_cache_3168.py compiles the REAL readLatestCrashLog and the new helpers (cut from helperStuff.ino) with a fake LittleFS that counts opens per task: 50 REST requests = 0 opens on async_tcp, 1 loop-task read at boot, a file change reads once on the next loop pass, a refresh in flight answers none without reading; 7/7 green; red on the beta.474 code (helperStuff.ino and restAPI.ino of 7d2063993): setup error 'crashLogCacheGet() is not in helperStuff.ino', and with only the old restAPI.ino the handler test fails. Gate: tests/test_rest_no_littlefs_on_async_tcp.py now also follows calls from restAPI.ino into helpers whose body calls LittleFS.* (one level, any call, so writes count); red on the beta.474 restAPI.ino: sendDeviceCrashLog -> readLatestCrashLog; green now with four documented residuals (handleFilesystem->apilistfiles, handleFirmware->apifirmwarefilelist, handleSAT->writeSettings (a settings.ini WRITE on async_tcp), sendFilesystemHashCheck->getFilesystemHash) in ALLOWED_VIA_HELPER with follow-up TASK-3171, which also names the static file serves (reboot_log.txt, crashlog.log, coredump). Shared harness: the GCC atomic shims moved into tests/test_crashlog_coredump.py STUBS (MSVC host compiler). Related tests green: crashlog_coredump 10, reboot_log_time_not_set 3, dallas_labels 12, sat_markers 8, fsexplorer 2, test_reboot_log_reset_raw. WORDING: this REDUCES exposure (the route a tool polls no longer reads flash on async_tcp); the stall in spi_flash_disable_interrupts_caches_and_other_cpu and why ipc0/ipc1 did not run stay UNKNOWN. OPEN: AC3 bench (no regression, not proof), the bump at landing (src changed: one bump when it lands, commits made with the bump hook off for the intermediate), and the second-reader pass on the diff.

Bench-tester 2026-11-29 (beta.504+b4467c7 on .63, evidence OTGW-field-data/bench-63/2026-11-29_b4467c7/EVIDENCE_beta504_b4467c7.md): RAM-pair route proven on hardware: delete of reboot_log.txt gives none; a synthetic 2-line crash file uploaded as reboot_log.txt shows as available true with that summary/details within 3-8 s; delete gives none again; saved copy restored byte-identical; bootcount 487 unchanged. After a filesystem OTA (boot 487 to 488) the route answers none while reboot_log.txt holds only normal resets (the route reports abnormal reboots only). AC3 NOT ticked: the 5 s poll for 1 h on .76 and .63 was not run; the 60 min plain soak on .63 (snap job GET /reboot_log.txt and /crashlog.log every 301 s, not the 5 s poll) was clean: bootcount 487 constant, no TWDT. NOT evidenced: the 5 s x 1 h poll on either unit, a delete/upload of another file leaving the answer unchanged.

2026-12-10 backlog audit: AC1, AC2, AC5, AC6 ticked earlier; code on origin/dev (a8a598948, lane commits 1d994dc04 and 67980be16), first in beta.504 (git tag --contains).

Waiver AC3 (Robert, interactive 20:13 on 2026-12-10, relayed by the coordinator): "Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon."

Waiver AC4 (Robert, interactive 20:13 on 2026-12-10, relayed by the coordinator): "Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon."

Waiver AC3 (Robert, interactive 20:13): "'Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon.'"

Waiver AC4 (Robert, interactive 20:13): "'Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon.'"
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1, AC2, AC5 and AC6 ticked with evidence in the notes (red/green host tests, gate also catches a LittleFS call through a helper, residual named, writes counted). Code on dev, first in v2.0.0-beta.504. Forced Done by maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Open AC: AC3 bench-tester polls /api/v2/device/crashlog every 5 s for 1 h on .76 and .63 (no-regression check, no TWDT, bootcount constant); AC4 wording says exposure REDUCED, not 'TWDT fixed'. Risk that stays: the task watchdog (TWDT) is not proven fixed: the stall inside spi_flash_disable_interrupts_cache is not removed, only a frequently polled async_tcp flash read is; the field rate was low, so a one-hour bench is no proof either way. Follow-up: TASK-3171 (REST handlers that still reach LittleFS through a helper on async_tcp, residual of this task).
<!-- SECTION:FINAL_SUMMARY:END -->
