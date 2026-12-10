---
id: TASK-3114
title: >-
  PS=1 summary parser: dtostrf/utoa into valueBuf[12] overflows on a 9+ digit
  float field (found by TASK-2976 fuzz)
status: To Do
assignee: []
created_date: '2026-11-27T05:31:00Z'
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
- [ ] #1 A PS=1 summary field with 9+ digits or an exponent is rejected or formatted without writing past valueBuf
- [ ] #2 tests/test_fuzz_ot_line_bridge.py KnownFinding test flipped to expect no crash
<!-- AC:END -->
