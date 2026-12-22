---
id: TASK-2976
title: >-
  Host fuzz tests against the real REST settings, OT line and MQTT command
  parsers
status: To Do
assignee:
  - '@claude'
created_date: '2026-11-20T16:25:00Z'
updated_date: '2026-12-22T11:58:10Z'
labels:
  - parked
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1108000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
test-pyramid gap analysis 2026-11-20 (Robert). Goal: find crashes and memory errors in input parsers on the host, before a malformed message from the network or the bus does it on a unit. Fuzz the REAL parser code with the compile-the-real-code pattern (as tests/test_bridge25238_sat_filter.py), never a re-implementation: (1) the REST settings POST / JSON input path, (2) the OT line parser and the ADR-217 port-25238 bridge line filter, (3) the MQTT command dispatch (ADR-078 tables). Tool choice per the reuse rule: compare at least two open-source options on primary sources (for example libFuzzer, which MSVC and clang support with -fsanitize=fuzzer; atheris; Hypothesis for a seeded property harness; or a deterministic seeded random harness) and record the choice and why in the task notes. Runs in scripts/run_tests.py with a time cap so the suite stays fast; every crash found becomes a regression test case.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Tool choice recorded in the notes: at least two candidates compared (licence, Windows/MSVC support, maintenance), with the reason for the choice
- [ ] #2 One harness per parser (REST settings JSON, OT line + ADR-217 bridge filter, MQTT command dispatch) that compiles the real source
- [ ] #3 Each harness runs at least 1 minute without a crash, or every crash found is filed as a task with its reproducer committed as a test case
- [ ] #4 AddressSanitizer and UndefinedBehaviorSanitizer on where the host compiler supports them (say which); run_tests.py runs the harnesses with a time cap and stays green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Parked by coordinator 2026-12-19, 22 days idle, dev has no capacity, resumes when heavy slots are free; TASK-3114 AC2 waits on it.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
