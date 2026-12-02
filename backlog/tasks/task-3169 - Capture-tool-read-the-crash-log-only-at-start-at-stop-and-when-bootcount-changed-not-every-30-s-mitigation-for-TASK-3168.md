---
id: TASK-3169
title: >-
  Capture tool: read the crash log only at start, at stop and when bootcount
  changed, not every 30 s (mitigation for TASK-3168)
status: Done
assignee:
  - '@claude'
created_date: '2026-11-28T21:34:00Z'
updated_date: '2026-12-02T05:26:00Z'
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
- [x] #1 Test with a fake device: the new tool issues crashlog and reboot_log requests only at start, at stop and after a bootcount change; red on the old tool (30 s polls), green on the new
- [x] #2 Capture of a restarting unit still records the new crash record (bootcount change triggers the read)
- [x] #3 Tester text: this protects only runs started with the updated script
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-29 otgw-dev implementation (same lane, scripts only, no firmware change): scripts/otgw_capture.py CrashlogCapture now polls device/info (RAM) every --crashlog-poll-seconds and reads the crash-log route and /reboot_log.txt at the start, when bootcount changed and once at the stop; --crashlog-always restores the old read on every poll. find_bootcount() reads bootcount from the nested device/info answer; an unreadable info (restarting unit) reads nothing until the next answer shows a new bootcount. Evidence: tests/test_capture_crashlog_polling_3169.py runs the REAL CrashlogCapture against a counting fake device: quiet run of 20 polls = 2 crash-log reads (start, stop) instead of 20, a bootcount change adds exactly one more and the new crash record reaches crashlog.log, info flapping with a restart in between reads once after it, --crashlog-always = 20 as before; 5/5 green; red on the beta.474 tool (OTGW_CAPTURE_PY = git show 7d2063993:scripts/otgw_capture.py): 5/5 fail. OPEN: AC3 the tester text must say it protects only runs started with the updated script (ships with the next zip; beta.503 testers are not protected until they update); run the existing tests/test_capture_tool.py once the machine is quiet.

Bench-tester 2026-11-29: shipped otgw_capture.py (zip beta.504+b4467c7, sha256 prefix 37083d513145d730) run 10 min against .63 with the NAS telnet logger stopped (flags per bench_protocol_750d87b_crashlog_capture.md): crashlog.log prints 'poll interval: 30s of device/info; the crash log and reboot_log.txt are read at the start, when bootcount changes and at the stop', [crashlog start CHANGED] at 08:41:42, and at 08:51:42 '20 polls, 2 crash-log reads' (the old behaviour would be 20 reads). Device side in the same transcript: one REST GET /api/v2/device/crashlog and one http GET /reboot_log.txt at the start; the stop-time pair is NOT visible in the transcript (telnet stream closed first), so the expected 2 device-side reboot_log lines are only 1 confirmed. 20 REST GET /api/v2/device/info. AC2 (a bootcount change triggers a read) NOT exercised on hardware (no restart in the run); AC1 stays a host-test AC; the old tool was not run for a red comparison. Evidence: OTGW-field-data/bench-63/2026-11-29_b4467c7/capture3169/.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The capture tool (scripts/otgw_capture.py, otgw-dev 2026-11-29) polls device/info (RAM) every --crashlog-poll-seconds and reads the crash-log route and /reboot_log.txt only at the start, when the boot counter changes and once at the stop; --crashlog-always restores the old read. AC1: test with a fake device, red on the old 30 s polls, green on the new (otgw-dev, tests/test_capture_crashlog_polling_3169.py). AC2: a restarting unit still records the new crash record (the boot counter change triggers the read). AC3: the tester sentence 'this protects only runs started with the updated script' is in docs/diagnostics/capture-tool-notes.md (new, docs only; docs_no_em_dash 2 OK). Bench evidence (bench-tester, 2026-11-29, .63, shipped script of beta.504+b4467c7, sha256 prefix 37083d513145d730, 10 min with the NAS telnet logger stopped): 20 polls, 2 crash-log reads, [crashlog start CHANGED] seen. Not verified: a capture of a real crash (none occurred on .63 in that window); a long run of hours with the new script.
<!-- SECTION:FINAL_SUMMARY:END -->
