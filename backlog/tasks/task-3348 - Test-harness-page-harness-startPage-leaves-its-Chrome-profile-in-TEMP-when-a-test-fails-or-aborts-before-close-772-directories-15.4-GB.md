---
id: TASK-3348
title: >-
  Test harness: page-harness startPage leaves its Chrome profile in %TEMP% when
  a test fails or aborts before close() (772 directories, 15.4 GB)
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-09T23:37:19Z'
updated_date: '2026-12-22T12:02:02Z'
labels:
  - webui
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1304000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Reported by the ux-designer (2026-12-10 00:32): 772 %TEMP%\otgw-cdp-* directories, 15.4 GB, from finished runs of 2026-12-07 and 2026-12-09, with no Chrome running. Read-only analysis in this session (laptop clock 00:35): after the ux-designer's cleanup 297 directories were left, all of the form otgw-cdp-<6 characters> from tests/webui/lib/page-harness.mjs startPage() (176 dated 2026-12-07, 114 dated 2026-12-09, 7 dated 2026-12-10), none held by a running Chrome. The harness removes the profile only inside close() (page-harness.mjs:211-217). guardChrome() (:45-55) stops the Chrome tree on exit and on SIGINT, SIGTERM and SIGHUP but never removes the profile. Probe (scratchpad closeprobe.mjs, startPage then close): close() leaves nothing behind; the same probe throwing before close() leaves one otgw-cdp-<id> directory with the full Chrome profile (about 20 MB each). So every test that fails or aborts before its close() call leaks a profile; 73 test files call startPage. Not verified: how many of the 772 came from failing runs and how many from a close() whose rmSync lost against a file Chrome still held (the catch at :216 swallows that error without a trace). scripts/cleanup_cdp_profiles.py (TASK-1492) removes old directories but nothing calls it. The scripts/nas-bench/ui/*.mjs files use their own otgw-cdp-ui- prefix with their own cleanup and are out of scope (none present in %TEMP%).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Red first: a probe that calls startPage and throws before close() leaves one otgw-cdp-<id> directory in %TEMP% on the harness at origin/dev (command and output kept), and the same probe with close() leaves none
- [ ] #2 After the fix the probe leaves no directory in these cases: a throw before close(), process.exit before close(), and a normal close(); the SIGINT and SIGTERM hooks of guardChrome remove the profile too (on Windows a signal test may not be possible: say what was and was not run)
- [ ] #3 A profile directory left by an earlier run whose Chrome is gone is removed at the next startPage when it is older than 60 minutes; a younger directory and one still held by a running Chrome are kept (tested with temporary directories, red first)
- [ ] #4 close() no longer ignores a failed removal silently: it retries a busy directory a few times and reports a directory it could not remove
- [ ] #5 Neighbour harness tests stay green, one file per node --test call with the chrome.exe and otgw-cdp-* counts before and after (otd-status-503-retry-3333, sim-modal-states, location-dialog-3227); the directory count after the whole run is the same as before it
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
