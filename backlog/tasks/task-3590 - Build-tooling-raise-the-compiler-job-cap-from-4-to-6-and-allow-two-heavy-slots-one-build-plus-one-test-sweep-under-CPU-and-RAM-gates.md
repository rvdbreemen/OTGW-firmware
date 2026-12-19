---
id: TASK-3590
title: >-
  Build tooling: raise the compiler job cap from 4 to 6 and allow two heavy
  slots (one build plus one test sweep) under CPU and RAM gates
status: Done
assignee:
  - '@claude'
created_date: '2026-12-19T14:52:00Z'
updated_date: '2026-12-19T14:55:47Z'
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
- [x] #1 build.py PIO_MAX_JOBS is 6 and the pio_jobs() docstring says 6; tests/test_build_jobs.py is RED on the old cap (default 6 on a 16 CPU machine, env value 12 clamps to 6) and GREEN on the new cap; an env value above 6 still clamps, a value below it is kept, invalid values fall back
- [x] #2 CLAUDE.md, AGENTS.md and docs/guides/agent-build-and-bench.md say at most 6 compiler jobs and carry one dated sentence (2026-12-19, Robert's words 'Twee slots en 6 compilerjobs') for the two heavy slots with their two gates (Processor Time below 60 percent, free physical RAM above 16 GB), the commit charge gates unchanged and one build at a time unchanged
- [x] #3 The shared AGENT-CORE block is still identical in CLAUDE.md, AGENTS.md and .github/copilot-instructions.md (tests/test_adr_governance.py passes) and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Write the failing test change first (cap 6) and show it RED on the old cap. 2. Change PIO_MAX_JOBS and the docstring, show GREEN. 3. Update the three wording lines (and the Dutch process doc line that names 4 jobs). 4. Run test_build_jobs, test_adr_governance, test_docs_no_em_dash and evaluate.py --quick single-file while Processor Time is below 80 percent; no build is run. 5. One commit, slot from the coordinator, plain push, read back.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-19 otgw-docs: pushed as ff5d6ec13 (737eac543..ff5d6ec13, ls-remote equal, git cherry empty). AC1: tests/test_build_jobs.py with cap 6 on the OLD build.py: 4 failed, 4 passed (RED); after the change 8 passed (GREEN); env above 6 clamps, 5 and 6 kept, invalid values fall back. AC2: wording in CLAUDE.md:63, AGENTS.md:170, docs/guides/agent-build-and-bench.md:7 and docs/process/agentic-setup.md (2 lines), dated 2026-12-19 with 'Twee slots en 6 compilerjobs'. AC3: test_adr_governance, test_docs_no_em_dash and test_build_jobs 27 passed; python evaluate.py --quick Total 113, Passed 106, Failed 0, exit 0. Not verified: no build was run; whether 6 jobs stay inside the commit charge gates is the first 6-job build observation for the next builder (commit charge peak), which the coordinator adds to the runbook.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
build.py caps compiler jobs at 6 (PIO_MAX_JOBS, was 4) and the two heavy slots (one build plus one test sweep, Processor Time below 60 percent and free physical RAM above 16 GB, commit charge gates unchanged, one build at a time machine-wide) are written into CLAUDE.md, AGENTS.md, docs/guides/agent-build-and-bench.md and docs/process/agentic-setup.md, dated 2026-12-19 with Robert's words 'Twee slots en 6 compilerjobs' (interactive CLI about 15:5x, relayed by the coordinator). Evidence: AC1 test_build_jobs RED 4 failed on the old cap, GREEN 8 passed; AC2 the four files; AC3 27 passed plus evaluate.py --quick 106 passed, 0 failed. Commit ff5d6ec13 on origin/dev. Not verified: no build ran; the commit charge peak of a 6-job build is the next builder's first observation.
<!-- SECTION:FINAL_SUMMARY:END -->
