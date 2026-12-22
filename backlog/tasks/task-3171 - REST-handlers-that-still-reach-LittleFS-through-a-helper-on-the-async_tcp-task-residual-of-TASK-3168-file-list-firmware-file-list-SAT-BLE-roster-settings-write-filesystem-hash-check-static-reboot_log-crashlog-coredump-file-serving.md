---
id: TASK-3171
title: >-
  REST handlers that still reach LittleFS through a helper on the async_tcp task
  (residual of TASK-3168): file list, firmware file list, SAT BLE roster
  settings write, filesystem hash check, static reboot_log/crashlog/coredump
  file serving
status: To Do
assignee: []
created_date: '2026-11-28T23:55:00Z'
updated_date: '2026-12-22T11:59:13Z'
labels:
  - bug
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1208000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3168 moves the crash-log route to a RAM cache and extends the TASK-1899 gate (tests/test_rest_no_littlefs_on_async_tcp.py) to follow calls from restAPI.ino into helpers whose own body calls LittleFS. The first run of that scan on origin/dev 5b97013ea (after the crash-log fix) lists four handlers that still reach LittleFS through a helper on async_tcp: handleFilesystem -> apilistfiles (directory listing), handleFirmware -> apifirmwarefilelist (directory listing and GetVersion reads), handleSAT -> writeSettings (the BLE roster routes write settings.ini: a flash WRITE on async_tcp), sendFilesystemHashCheck -> getFilesystemHash (reads the filesystem hash file). They sit in ALLOWED_VIA_HELPER with this task as follow-up. Also the static file serves are flash reads on async_tcp by design (file response through the web-file gate): GET /reboot_log.txt (polled by the capture tool every 30 s until TASK-3169), /crashlog.log, /api/v2/device/coredump (reads the coredump partition at capture start and stop). Same hazard class as the gruijter beta.474 task watchdog (cross-core flash operation stalls the loop task); the stall mechanism and why ipc0/ipc1 did not run stay UNKNOWN, so the work reduces exposure, it does not prove a fix. Candidate approach per handler: serve a RAM copy prepared on the loop task (as TASK-3168 does for the crash log) or run the flash work on the loop task and answer asynchronously; the BLE roster write can use the existing deferred settings flush. Prioritise by poll frequency (any route a tool polls) before the rest.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Each entry of ALLOWED_VIA_HELPER is removed (handler serves RAM or does its flash work on the loop task) or kept with a written reason; the gate stays green
- [ ] #2 The polled static routes (reboot_log.txt, crashlog.log, coredump) have a decision: moved off async_tcp, or accepted with the evidence that no tool polls them (TASK-3169 done)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
