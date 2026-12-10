---
id: TASK-3389
title: >-
  Process doc: no-overtest gate table in pr-checklist.md and test-runner.md, fix
  the stale ESP8266 and python build.py lines
status: To Do
assignee: []
created_date: '2026-12-10T22:05:40Z'
labels:
  - docs
  - process
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1321000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Docs only. From the 2026-12-10 optimisation audit (plan items A1 and A5, source: the coordinator's audit plan opt_plan.md sections 2 and 3). Today a task pays one to three full test sweeps that add no evidence (one sweep alone took 64 min under load, an estimate from the audit), and docs/guides/pr-checklist.md still tells agents to build ESP8266 and run python build.py, which the hard rules forbid. This task writes down which change type must run what and what must not be rerun, in one authoritative place, and fixes the stale lines. No gate, hook or script changes. Evidence rules that never relax stay: bug fixes keep red on old code and green on the fix, every pushed githash gets a build and a ledger line, the bench-tester flashes and checks the githash.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 docs/guides/pr-checklist.md carries the change-type table with a must-run and a must-not-rerun column for: backlog, docs, .claude, .wolf and *.md only; scripts, bin and tests only; build.py, evaluate.py and .githooks; firmware, one component; shared code; web UI data files; after a pure restack; heavy mutant and convergence tests, followed by the evidence rules that never relax
- [ ] #2 docs/guides/test-runner.md points to that table (one authoritative copy, no second copy that can drift) and states: --changed is recomputed against origin/dev after every rebase, never reused from before it, and is read on the files that really changed (banner-only version churn selects 388 of 533 test files, the audit's measurement, so a selection made on banner churn is not a selection)
- [ ] #3 The full-sweep rule is written once: the developer runs the full sweep once, on the final rebased head, when shared code changed; intermediate lane commits run only the targeted red/green test plus evaluate.py --quick; docs and task-file-only changes run none
- [ ] #4 The stale lines of pr-checklist.md (13-15, 46, 77, 78 at origin/dev 05b7604a3) no longer tell dev agents to build ESP8266 or run python build.py: they name build.bat and ./build.sh, ESP8266 wording stays only where it is marked as the 1.x line; evidence: grep -n 'python build.py\|ESP8266' docs/guides/pr-checklist.md before and after, quoted
- [ ] #5 Docs-only commit: python scripts/run_tests.py --changed and evaluate.py --quick show no new FAIL, counts quoted; no hook, gate or script is changed by this task
<!-- AC:END -->
