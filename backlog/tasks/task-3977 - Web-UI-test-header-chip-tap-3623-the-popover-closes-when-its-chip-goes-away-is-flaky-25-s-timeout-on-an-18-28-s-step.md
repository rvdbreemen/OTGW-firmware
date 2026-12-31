---
id: TASK-3977
title: >-
  Web UI test header-chip-tap-3623 'the popover closes when its chip goes away'
  is flaky (25 s timeout on an 18-28 s step)
status: Done
assignee: []
created_date: '2026-12-30T18:27:00Z'
updated_date: '2026-12-31T01:40:09Z'
field_updated_at:
  status: '2026-12-31T01:40:09.306Z'
  content: '2026-12-31T01:40:09.306Z'
labels:
  - webui
  - tests
milestone: 2.1.0
dependencies: []
priority: low
workflow_history:
  - at: '2026-12-31T01:40:09Z'
    from: To Do
    status: Done
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Test header-chip-tap-3623 'the popover closes when its chip goes away' is flaky: it waits 25 s for something that takes 18-28 s; it fails also on the page from before TASK-3955 (noted by Claude-webui; 3 of 3 green when it succeeds). Not for 2.0.2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 header-chip-tap-3623 passes reliably (repeat runs) by increasing the timeout or making the wait deterministic; evaluate.py --quick green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 02:39 Claude-dev-2. Cause: v2.js gives each tab a random poll phase, TAB_PHASE_MS = 0 to 15 s. The first repeated health poll comes 15 s plus that phase after the page opens, and the chip goes away on that poll. The test waited 25 s from the tap. Measured with a fixed phase: 0.5 passes (26.1 s for the whole test), 0.85 and 0.99 fail on 'the chip is gone after the poll'. From those times the border is near 0.75, so about one run in four was red (calculated, not counted).
Fix, in the test only: the phase is fixed at 0 for this test, as frost-protection-3772 and v2-navigation already do. OTGW_PHASE=0.99 shows the old failure.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: with the phase fixed at 0 the test passed 13 of 13 runs (18.2 to 18.8 s, the wait is 25 s) and the whole file passes 9 of 9. It still finds the defect it is for: with the line that closes the popover removed from a copy of v2.js, it fails. evaluate.py --quick: 115 passed, 2 warnings (w5500.h header guard, SAT-develop not checked out in this worktree), 0 failed. No firmware or web UI code changed. Not run: the whole web UI test series. Logs: OTGW-field-data/_evidence/task-3977/.
<!-- SECTION:FINAL_SUMMARY:END -->
