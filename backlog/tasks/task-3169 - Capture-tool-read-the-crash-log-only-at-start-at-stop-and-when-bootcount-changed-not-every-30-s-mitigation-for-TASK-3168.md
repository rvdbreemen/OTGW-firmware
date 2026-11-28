---
id: TASK-3169
title: >-
  Capture tool: read the crash log only at start, at stop and when bootcount
  changed, not every 30 s (mitigation for TASK-3168)
status: To Do
assignee: []
created_date: '2026-11-28T21:34:00Z'
labels:
  - tools
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1204000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
scripts/otgw_capture.py CrashlogCapture polls GET /api/v2/device/crashlog AND GET /reboot_log.txt every --crashlog-poll-seconds (default 30 s, otgw_capture.py:4103), i.e. 2 x 2,880 flash-touching requests in a 24 h run. The gruijter beta.474 task watchdog (TASK-3168, core dump: async_tcp in a cross-core flash read from sendDeviceCrashLog) was hit by exactly that poll. Script-only mitigation, no firmware: read the crash log (and reboot_log.txt) at start, at stop, and whenever device/info bootcount changed since the last poll (the tool already reads device/info); keep a flag or option for the old interval if someone wants it. It ships with the next flash zip, so it does NOT protect testers on beta.503 until they update the script: the tester text must say so. Scope decision: own task (the tar.xz container change is TASK-3166). No firmware change, no bump. Other pollers checked 2026-11-28: the web UI reads device/crashlog only when Advanced > Debug opens (v2.js fetchDebug, not a timer); scripts/loadtest_*.py and json_golden.py are repo test tools, not in the flash zip; ota_flash.py is not in the zip.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Test with a fake device: the new tool issues crashlog and reboot_log requests only at start, at stop and after a bootcount change; red on the old tool (30 s polls), green on the new
- [ ] #2 Capture of a restarting unit still records the new crash record (bootcount change triggers the read)
- [ ] #3 Tester text: this protects only runs started with the updated script
<!-- AC:END -->
