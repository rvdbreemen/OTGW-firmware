---
id: TASK-3398
title: >-
  ADR judge: find why it takes minutes per commit, then make it fast enough to
  switch on by default
status: To Do
assignee: []
created_date: '2026-12-10T23:18:22Z'
labels:
  - tooling
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1330000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The pre-commit ADR check has been off by default since 2026-05-31 (.githooks/pre-commit lines 84-88, ADR_KIT_HOOK_DISABLE:-1). Coordinator measurement 2026-12-11 (bin/adr-judge, 321 ADRs in docs/adr, memory-tight machine, no --llm): an 888-line diff ran 7 min with empty output and was stopped; a 13-line diff did not finish in 100 s (timeout, rc 124). Cause unknown. Robert, interactive 2026-12-11: "ja, maak taak aan, en voer hem met prioriteit uit." Execution by a separate agent, read-only diagnosis first. Until this task is Done and Robert says yes, no automatic gate checks ADR-101 and ADR-177 (CLAUDE.md and AGENTS.md say so since d6578c9db).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Cause found with --profile or a stack sample, quoted, on a quiet machine (state the commit charge)
- [ ] #2 A normal commit diff is judged in 10 s or less, measured on 3 real diffs (old versus new numbers, same machine)
- [ ] #3 The declared gates of binding ADRs 088, 091, 097, 101, 146, 177, 201, 217, 239 and 242 are each reported as runnable by the hook, by evaluate.py or by a test, with the gap list
- [ ] #4 Only after ACs 1 to 3 and Robert's explicit yes: the default is flipped and the CLAUDE.md and AGENTS.md ADR-101/177 wording is restored in the same commit; tests/test_adr_governance.py and tests/test_agent_core_block.py green
- [ ] #5 The plugin part (adr-kit repo rvdbreemen/adr-kit, plugin cache 0.61.1) is fixed upstream or the local workaround is named
<!-- AC:END -->
