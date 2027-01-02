---
id: TASK-4065
title: Remove TASK numbers from the manual
status: Done
assignee:
  - '@claude-docs'
created_date: '2027-01-02T08:40:00Z'
updated_date: '2027-01-02T09:04:00Z'
labels:
  - docs
milestone: 2.1.0
dependencies: []
priority: low
field_updated_at:
  status: '2027-01-02T08:46:19.349Z'
  content: '2027-01-02T08:46:19.349Z'
workflow_history:
  - at: '2027-01-02T08:46:19Z'
    from: To Do
    status: Done
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-02 08:45: remove TASK-NNN references from docs/manuals/** in all languages; only the manuals, release notes and CHANGELOG keep their refs. Owner @claude-docs; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02: test tests/test_manual_no_task_numbers.py landed separately (af70068b9); gate wiring (INSTRUCTION_TESTS) pending. File repaired from 96104cadf (duplicate field_updated_at).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Removed every task number from docs/manuals (EN and NL, 239 places). Most stood between brackets and are gone; 18 sentences (9 per language) were written again so that they still read well. docs/MANUAL.md is generated again, and build_manual.py no longer writes a task number in its first lines. ADR numbers and the numbers of the decision register stay. Evidence: a script compared every changed line word by word, and only task numbers and those sentences differ; a search for task numbers in the manuals finds 0. Tests: test_manual_generated, test_docs_no_em_dash and the other tests that read the manual are green, evaluate.py --quick 0 failed, 85 links without an error. Eight headings lost their number, so their link address changed; no link in the repo used the old ones. Not checked: links from outside the repo.
<!-- SECTION:FINAL_SUMMARY:END -->
