---
id: TASK-3665
title: >-
  Field rule of 2026-12-17: put it in the AGENT-CORE block with its conditions,
  or limit it to the December backlog
status: Done
assignee: []
created_date: '2026-12-21T23:24:45Z'
updated_date: '2026-12-22T00:01:29Z'
labels:
  - process
  - agentic
milestone: 2.0.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: high
ordinal: 3651000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On 2026-12-17 Robert gave a hard rule (quoted in the notes of TASK-3480): when the code has landed, bench results stay away and the beta is published, the code proves itself in the field and the task can be closed; "Bench test = Host test"; the hard stop is that there must be a red/green test. The text stands in 52 backlog files and in no instruction file, guide, skill or changelog row. The AGENT-CORE block still says that a criterion is ticked only with evidence from the session and that a waiver is a quote per criterion. A new session, Codex or a reviewer knows only the strict rule. The rule also asks nothing back from the field: no report counts as proof.

Robert decides. Options:
A. In the core block with three conditions: a red/green test, a named public beta, and a field signal that is read back (remote telemetry or a tester report). A task without a signal stays In Review.
B. Literally as said on 2026-12-17, without reading back. Fits the tasks closed so far; "no report" then counts as proof.
C. A one-time clean-up of the December backlog; the strict rule stays and new tasks wait for the bench again.

Recommendation: A. No complaints says little when nobody knows whether the path was used. Largest risk: telemetry exists only on boards with PSRAM and with the user's consent, so part of the criteria gets no signal.

The label needs-maintainer-ok keeps the auto-advance away from this task until he has chosen.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F30) and chapter 14 (P26, question 7). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Robert's choice is quoted in the notes with its message id or "interactive, HH:MM"
- [x] #2 The chosen text is in the "Done needs evidence" bullet of the AGENT-CORE block, word for word the same in CLAUDE.md, AGENTS.md and .github/copilot-instructions.md; tests/test_agent_core_block.py passes
- [x] #3 docs/process/directive-changelog.md has a row for the rule
- [x] #4 implement-next-task and the Done steps of the release skills do not contradict it
- [x] #5 With option A: the rule says what happens to a criterion without a field signal, and names TASK-3482 as the place where the signal is read back
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in a Cowork session, 2026-12-22 (read between 00:43 and 00:46): "Voer uit zoals jij voorstelt." He answered a table that named this choice: F30 A, in the core block with three conditions.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The rule with three conditions is in the "Done needs evidence" bullet, equal in the three files; "Field proof" in docs/guides/agent-build-and-bench.md has the detail, says that a criterion without a signal stays open and names TASK-3482. Two changelog rows. Tasks closed on the rule of 2026-12-17 before today are not reopened.
<!-- SECTION:FINAL_SUMMARY:END -->
