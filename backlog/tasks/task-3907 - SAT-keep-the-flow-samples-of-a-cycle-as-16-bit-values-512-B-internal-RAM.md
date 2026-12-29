---
id: TASK-3907
title: 'SAT: keep the flow samples of a cycle as 16 bit values, 512 B internal RAM'
status: To Do
assignee: []
created_date: '2026-12-27T08:22:07Z'
updated_date: '2026-12-29T19:45:08Z'
field_updated_at:
  content: '2026-12-29T19:45:08.576Z'
labels:
  - heap
  - sat
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3863000
workflow_history:
  - at: '2026-12-27T08:22:13Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Proposal 4 of the memory report of 2026-12-27. _flow_samples (SATcycles.ino:110) holds 256 floats. Hundredths of a degree in 16 bits, as _tail_ctrlErr, _tail_reqSp and _hcr_samples already do, save 512 B in every build. The rounding is at most 0.005 degrees in the statistics of a cycle (p10 and p90). Computed, not built.

Robert, interactive in the coordinator session, 2026-12-27, 09:15, asked for which memory gains a task for 2.0.1 may be made; one of his ticks: "_flow_samples int16, 512 B". The option said: a small change in the SAT statistics, with a comparing test.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test on the real code compares the verdict on a cycle before and after the change for the same samples, also close to the limits between verdicts; a difference is named and explained
- [ ] #2 An unknown or impossible flow temperature gives the same result as before
- [ ] #3 check_static_ram.py before and after on the same commit base is in the notes, and the limit is lowered in the same change
- [ ] #4 python evaluate.py --quick shows no new FAIL and the SAT tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
