---
id: TASK-3145
title: >-
  flash_esp.py: the refusal message (no partition table with the
  firmware/filesystem image) goes to stderr after the 'Flashing...' header and
  is missing from a combined log
status: In Progress
assignee:
  - '@otgw-poc-dev'
created_date: '2026-11-27T22:24:00Z'
updated_date: '2026-12-07T20:41:26Z'
labels:
  - tooling
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1191000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Seen 2026-11-27 on the ADR-298 guard test A2 (beta.482+ba0857b, .76 on the old table, otgw-bench-tester): 'flash_esp.py --board esp32 -p COM4 -f <new ino> -s <new littlefs> -y' exits 1 as intended (nothing written: table, NVS-independent unit state and fwversion unchanged), but the refusal text ('Refusing to write the firmware or filesystem image without a partition table: this tool cannot check which table the unit has...') is written to stderr AFTER the stdout 'Flashing Nodoshop OTGW32 (ESP32-S3)' header. With stdout and stderr merged into one file (2>&1 under Windows buffering) the log ended at the header with exit 1 and no reason; only a separate stderr capture showed the message. A tester or a CI log reading only stdout sees a silent exit 1. Fix: print the refusal on stdout as well (or flush both in order), and use the same wording as flash_otgw (which says 'Run a one-time migration first: --migrate'). Evidence: OTGW-field-data/bench-61/2026-11-28_adr298/run/A2_flash_esp_py.log (merged, no message) and A2_flash_esp_py_run2.log + .err (message on stderr). Small; may ride the Sunday tool merge.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The refusal text of flash_esp.py appears in the stdout log (and stays on stderr), in order after the header; a host test runs the refusal path and asserts the text on stdout, red on the current code
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Fix (otgw-poc-dev, 2026-12-07, host only, never flashed, no unit, no build; flash_esp.py is bench-tester tooling, only the bench-tester runs it against a unit). Cause: print_error() writes to stderr only, so the refusal (flash_esp.py components_without_table_problem, call site in flash_device) never reached a log that captures stdout. Fix: new print_refusal() prints the refusal on stdout (flushed) and on stderr; used at the refusal call site; the firmware/filesystem wording now also names the one-time migration (flash_otgw.bat / flash_otgw.sh --migrate), like flash_otgw.

Evidence, old vs new through the real CLI (python flash_esp.py --board esp32 -p COM99 -f <file> -s <file> -y, stdout and stderr captured separately, exit 1 on both, nothing written, port never opened): OLD (origin/dev): stdout log ends at the 'Flashing Nodoshop OTGW32 (ESP32-S3)' header, 'Refusing' count stdout 0, stderr 1. NEW: stdout ends with 'x Refusing to write the firmware or filesystem image without a partition table: ...', count stdout 1, stderr 1. Test: tests/test_flash_esp_refusal_on_stdout.py (5 tests) calls flash_device() with esptool mocked: on the old code 3 of 5 FAIL (text not on stdout for the firmware-alone and table-only refusals, no --migrate in the wording), the stderr test and the in-process merged-stream test pass on old code too (the merged-stream test shares one buffer, so it does not reproduce the Windows buffering of the field log; it guards the order only); on the fix 5 of 5 OK. python scripts/run_tests.py -j 1 test_flash_esp_refusal_on_stdout PASS 1.7 s, test_flash_esp_table_guard (6 tests) PASS, python evaluate.py --quick Passed 104 Failed 0.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: the refusal text now appears on stdout (flushed, after the header) and stays on stderr. Evidence: real CLI old vs new (stdout count of 'Refusing' 0 on origin/dev, 1 on the fix; stderr 1 on both), tests/test_flash_esp_refusal_on_stdout.py red on the old code (3 of 5), green on the fix (5 of 5), existing test_flash_esp_table_guard 6 of 6, evaluate --quick 104 passed 0 failed. Not verified: a real Windows 2>&1 file with the original buffering (the field log); no unit, no flash, by rule. Only the bench-tester runs flash_esp.py against a unit.
<!-- SECTION:FINAL_SUMMARY:END -->
