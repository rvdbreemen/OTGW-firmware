---
id: TASK-3671
title: A change of a rule file needs a task or a changelog row
status: Done
assignee: []
created_date: '2026-12-21T23:25:04Z'
updated_date: '2026-12-22T00:00:19Z'
labels:
  - tooling
  - process
  - agentic
milestone: 2.0.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: low
ordinal: 3657000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Between 2026-11-29 and 2026-12-21 the AGENT-CORE block changed four times and one of the commits names a task. The commit-msg hook accepts [no-task] for every subject, also for a rule change; 294 of the 1,914 commits in that period carry it. The effect is finding F11: thirteen directives without a changelog row until 2026-12-22.

Robert decides. Options:
A. The hook asks for a task or a changelog row, first as a warning.
B. No gate; the changelog is brought up to date once per release.
C. Every rule change needs a task, without the changelog alternative.

Recommendation: A. The changelog row costs one line and is the part that gets lost.

The label needs-maintainer-ok keeps the auto-advance away from this task until he has chosen.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F27) and chapter 14 (P22, question 3). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Robert's choice is quoted in the notes
- [x] #2 With option A: commit-msg gives a warning, and after a week a refusal, when a commit changes the AGENT-CORE block, .claude/rules/** or a hook and has neither a TASK-NNN nor a new row in docs/process/directive-changelog.md
- [x] #3 The switch from warning to refusal is a constant that a person sets, not a date (see F32)
- [x] #4 A test covers: rule change with [no-task] only, with a task, with a changelog row, and a change that touches no rule file
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in a Cowork session, 2026-12-22 (read between 00:43 and 00:46): "Voer uit zoals jij voorstelt." He answered a table that named this choice: F27 A, a task or a changelog row, first as a warning.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC2: commit-msg pass 1c runs scripts/check_rule_change.py; a warning, ENFORCE = False. AC3: a constant, no date. AC4: tests/test_rule_change.py. Measured over the last 200 commits of dev: 0 would have warned, so no false alarm in that range.
<!-- SECTION:FINAL_SUMMARY:END -->
