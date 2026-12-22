---
id: TASK-3656
title: Align the stable release gate with the 60 minute cap on validation runs
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T23:08:00Z'
updated_date: '2026-12-21T23:09:00Z'
labels:
  - docs
  - release
dependencies: []
priority: medium
ordinal: 3642000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert decided on 2026-12-16 (interactive, 22:06: 'A / altijd 60 min') that every validation run is capped at 60 minutes, also for the stable candidate; longer running time comes from the telemetry of testers. The release-2x skill and one line of the beta-release-2x skill still ask for a long run of more than 24 h (text of 2026-11-25). On 2026-12-21 Robert ordered: '2. ja trek release 2x gelijk aan 60 minuten'.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 release-2x asks for a 60 minute soak on the exact production binary and no longer for a 24 h soak
- [x] #2 release-2x takes longer running time from the F1 field row of TASK-3482, with its signal, window and decision line unchanged
- [x] #3 No running instruction (skills, guides, CLAUDE.md, rules) still asks for a bench run longer than 60 minutes for the stable release
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Changed: release-2x Phase 0 step 2 and Phase 4, one sentence of beta-release-2x, two rows of the directive changelog, one row of the contradictions table in agentic-setup.md. Still open for Robert: how many tester units the field proof needs at least.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: release-2x Phase 0 step 2 now asks for a 60 min soak on the exact production binary; the 24 h soak is gone. AC2: it names row F1 of TASK-3482 (AC10 of TASK-1740) with the same signal, window and decision line. AC3: a search for 24 h in the release skills, implement-next-task, CLAUDE.md, AGENTS.md, the Copilot file, .codex and the build and PR guides finds only the F1 telemetry window, the replaced rule and the SAT 24 hour rule. Checks: evaluate.py --quick 108 passed, 0 failed; release and ADR governance tests OK (17 and 34, 1 skipped). Text only, no firmware change.
<!-- SECTION:FINAL_SUMMARY:END -->
