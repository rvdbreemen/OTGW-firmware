---
id: TASK-3590
title: >-
  Build tooling: raise the compiler job cap from 4 to 6 and allow two heavy
  slots (one build plus one test sweep) under CPU and RAM gates
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-19T14:52:00Z'
updated_date: '2026-12-19T14:52:57Z'
labels:
  - tools
milestone: 2.0.0
dependencies: []
ordinal: 3589000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive CLI about 15:5x on 2026-12-19, relayed by the coordinator: the laptop now has 63.9 GB RAM and 16 logical CPUs; his choice, quoted: 'Twee slots en 6 compilerjobs'. (1) build.py pio_jobs() caps at 6 instead of 4. (2) Two parallel heavy slots, one build plus one test sweep at the same time, only while Processor Time is below 60 percent and free physical RAM is above 16 GB. The commit charge gates are unchanged (start below 75, heavy below 80, hard 82) and one build at a time machine-wide stays. Build tooling: no src version bump.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 build.py PIO_MAX_JOBS is 6 and the pio_jobs() docstring says 6; tests/test_build_jobs.py is RED on the old cap (default 6 on a 16 CPU machine, env value 12 clamps to 6) and GREEN on the new cap; an env value above 6 still clamps, a value below it is kept, invalid values fall back
- [ ] #2 CLAUDE.md, AGENTS.md and docs/guides/agent-build-and-bench.md say at most 6 compiler jobs and carry one dated sentence (2026-12-19, Robert's words 'Twee slots en 6 compilerjobs') for the two heavy slots with their two gates (Processor Time below 60 percent, free physical RAM above 16 GB), the commit charge gates unchanged and one build at a time unchanged
- [ ] #3 The shared AGENT-CORE block is still identical in CLAUDE.md, AGENTS.md and .github/copilot-instructions.md (tests/test_adr_governance.py passes) and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Write the failing test change first (cap 6) and show it RED on the old cap. 2. Change PIO_MAX_JOBS and the docstring, show GREEN. 3. Update the three wording lines (and the Dutch process doc line that names 4 jobs). 4. Run test_build_jobs, test_adr_governance, test_docs_no_em_dash and evaluate.py --quick single-file while Processor Time is below 80 percent; no build is run. 5. One commit, slot from the coordinator, plain push, read back.
<!-- SECTION:PLAN:END -->
