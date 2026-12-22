---
id: TASK-3257
title: rare min_free_heap dip below 3 KB on baseline, unknown cause
status: To Do
assignee: []
created_date: '2026-12-04T16:53:00Z'
updated_date: '2026-12-22T11:59:42Z'
labels:
  - heap
  - bench
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1246000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Side finding of the TASK-3129 A/B (bench-tester, .76, 2026-12-04): a min_free_heap of 1852 B on the BASELINE build b75b7225d (beta.537, without the static echo change), not visible in the 1 Hz tcpring. The earlier 2120 B dip is therefore not caused by the key press alone. Cause unknown. Next step: read the hd_dip_* snapshot (deepest free-heap dip) of that boot and the telnet/tcpring lines around it; no fix proposed before a cause is found. Ledger: OTGW-field-data/_builds/2.0.0-beta.539.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Cause of the baseline min_free_heap 1852 B dip identified from hd_dip_* and the 1 Hz ring, or shown not reproducible in n boots
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
