---
id: TASK-3114
title: >-
  PS=1 summary parser: dtostrf/utoa into valueBuf[12] overflows on a 9+ digit
  float field (found by TASK-2976 fuzz)
status: Done
assignee:
  - '@claude'
created_date: '2026-11-27T05:31:00Z'
updated_date: '2026-12-20T13:07:59Z'
labels:
  - bug
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1169000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
publishPSSummaryFieldValue() (OTGW-Core.ino) formats an f88 field with dtostrf(value,3,2,valueBuf) into char valueBuf[12]. parseStrictFloat() accepts any strtod text up to 21 chars (fBuf[22] in processPSSummary), so a field like 1111111110 or 1e30 writes 13..40 bytes into 12: stack overflow, found by the host fuzz harness tests/test_fuzz_ot_line_bridge.py under AddressSanitizer. Arduino dtostrf takes no size (checked on arduino-esp32 master stdlib_noniso.c, not on the pinned core). Reach: PIC PS=1 summary lines, replayed /otgw_simulation.log. Fix idea: range-check the parsed value (reject |v| >= 1e5 or use snprintf into a bigger buffer). Reproducer: tests/test_fuzz_ot_line_bridge.py KNOWN_FINDING_CASE.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A PS=1 summary field with 9+ digits or an exponent is rejected or formatted without writing past valueBuf
- [x] #2 tests/test_ps_summary_f88_overflow.py is red on the pre-fix code (7e000e770: AddressSanitizer stack-buffer-overflow in vsprintf) and green on the fix (WSL g++ + ASan, Ran 2 OK)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Fix 2026-12-18: new parsePSSummaryF88() (OTGW-Core.ino, before splitPSSummaryPair) = parseStrictFloat + range check -128.0 <= v < 128.0 (f8.8 range, OT spec 4.2; also rejects nan/inf); the ot_f88 case of publishPSSummaryFieldValue() uses it, so dtostrf writes at most '-128.00'+NUL into valueBuf[12]. Test tests/test_ps_summary_f88_overflow.py compiles the real publishPSSummaryFieldValue() and parse helpers with -fsanitize=address and an Arduino-like dtostrf stub (sprintf, no size). Red on 7e000e770: AddressSanitizer stack-buffer-overflow in vsprintf on 1111111110/1e30. Green on the fix: 2/2 OK (1111111110, 1e30, -1e30, 128, -128.5, nan, inf rejected; 21.50, -12.25, 127.99, -128.00, 0 published as before). tests/test_otd_ps1_summary_pic.py OK. evaluate --quick 0 failed. ./build.sh esp32-combo beta.659 SUCCESS, flash 2,313,435 B. AC2 open: tests/test_fuzz_ot_line_bridge.py does not exist on dev (it lives only on the unlanded TASK-2976 lane), so its KnownFinding test cannot be flipped here; the new ASan test covers the same finding. AC2 closes when TASK-2976 lands its harness with the case flipped.

Host-test close-out 2026-12-20 (AC2): tests/test_fuzz_ot_line_bridge.py never landed on dev, so its KnownFinding case cannot be flipped; tests/test_ps_summary_f88_overflow.py is the test of this finding (real publishPSSummaryFieldValue() cut from OTGW-Core.ino, ASan, Arduino-like dtostrf stub). It was red on current dev for a new reason: the cut function sets sRBPflagsKnown (TASK-3580) and the test prelude did not declare it, so it did not compile (WSL g++: 'sRBPflagsKnown was not declared'); the laptop run_tests counted it as skipped (no host compiler), which hid it. Fixed in the test prelude (one static bool). Evidence, WSL g++ + ASan: current OTGW-Core.ino: Ran 2 OK; OTGW-Core.ino of the commit before the fix (7e000e770) through OTGW_SRC_DIR: Ran 2 FAILED (failures=1), AddressSanitizer stack-buffer-overflow in vsprintf (test_huge_values_rejected). AC2 as written names a file that does not exist: proposal, rewrite AC2 to 'tests/test_ps_summary_f88_overflow.py is red on the pre-fix code and green on the fix' (needs the maintainer or the coordinator; not ticked here).

AC2 rewrite 2026-12-20 14:07 (coordinator allowed, intent unchanged). ORIGINAL AC2 text: 'tests/test_fuzz_ot_line_bridge.py KnownFinding test flipped to expect no crash'. Reason: that fuzz file never landed on dev; tests/test_ps_summary_f88_overflow.py proves the same defect.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: test_ps_summary_f88_overflow.py (real publishPSSummaryFieldValue cut from OTGW-Core.ino, ASan) green on the fix, Ran 2 OK (WSL g++, 2026-12-20, commit 4f915a745 fixes the prelude so it compiles). AC2: red on the pre-fix OTGW-Core.ino of 7e000e770 (Ran 2 FAILED failures=1, AddressSanitizer stack-buffer-overflow in vsprintf, test_huge_values_rejected), green on the fix. AC rewritten by coordinator 14:07, reason: the named fuzz file tests/test_fuzz_ot_line_bridge.py never landed; Robert informed afterwards (coordinator reports). Original AC2 text is quoted in the notes. Not verified: laptop run_tests counts this test as skipped (no native host compiler), so it only runs where WSL g++ exists; no bench (host-only defect).
<!-- SECTION:FINAL_SUMMARY:END -->
