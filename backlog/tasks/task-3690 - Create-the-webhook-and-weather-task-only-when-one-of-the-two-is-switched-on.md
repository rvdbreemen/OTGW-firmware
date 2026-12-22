---
id: TASK-3690
title: Create the webhook and weather task only when one of the two is switched on
status: To Do
assignee: []
created_date: '2026-12-22T02:05:02Z'
labels:
  - firmware
  - heap
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3676000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The webhook task (8192 B stack plus its queue, 9486 B payload, about 10 kB with overhead, calculated) also runs the SAT weather fetch. It exists on every board, also when both features are off, which is the default. Create it at boot when the webhook or the weather is enabled. When one is enabled later, create it once from the loop task, retry when it fails, and show that a restart is needed; never delete it (TASK-1669). webhook.ino is in use by TASK-3617: start after that one has landed. Part of the heap lane Robert ordered on 2026-12-22 (interactive, 01:48): "Voer ALLE voorstellen uit."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real functions: no task when both are off; created at boot when one is on; created once when one is switched on later; mutants go red
- [ ] #2 POST /api/v2/webhook/test never creates the task itself and answers with an error when there is no task, instead of 200
- [ ] #3 A failed creation is retried and visible to the user
- [ ] #4 Bench OTGW32 with both off: median idle free internal heap at least 9000 B higher, 3 boots per arm
- [ ] #5 Bench Classic: weather switched on while the largest block is under 8192 B gives a fetch or a visible error
- [ ] #6 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->
