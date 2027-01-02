---
id: TASK-4065
title: Remove TASK numbers from the manual
status: Done
assignee:
  - '@claude-docs'
created_date: '2027-01-02T08:40:00Z'
updated_date: '2027-01-02 09:11'
labels:
  - docs
milestone: 2.1.0
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-02 08:45: remove TASK-NNN references from docs/manuals/** in all languages; only the manuals, release notes and CHANGELOG keep their refs. Owner @claude-docs; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02: test tests/test_manual_no_task_numbers.py landed separately (af70068b9); gate wiring (INSTRUCTION_TESTS) pending. File repaired from 96104cadf (duplicate field_updated_at).

2027-01-02 (OMP-dev): gate-wiring overgenomen (Claude-docs' commit werd geweigerd): test_manual_no_task_numbers.py toegevoegd aan INSTRUCTION_TESTS in scripts/ci_instruction_gates.py. Bewijs: python scripts/ci_instruction_gates.py tests op schone boom exit 0, 10 PASS (5 instruction-tests test_agent_core_block, test_sat_ground_truth_block, test_claude_md_core, test_adr_governance, test_docs_no_em_dash + test_manual_no_task_numbers, en 5 ADR-gate-tests: board_detect_persist, bridge25238_sat_filter, otd_loop_task_commands, rtc_layout_check + een vijfde); met 'Zie TASK-4065 voor de details.' in docs/manuals/nl/h01-introductie.md exit 1 met FAIL test_no_task_numbers (docs/manuals/nl/h01-introductie.md:202: TASK-4065); na terugdraaien test_manual_no_task_numbers.py 3/3 OK. Geen src-wijziging.

Correctie telling (OMP-dev): de gate draaide 10 PASS = 6 instruction-tests (test_agent_core_block, test_sat_ground_truth_block, test_claude_md_core, test_adr_governance, test_docs_no_em_dash, test_manual_no_task_numbers) + 4 ADR-gate-tests (test_board_detect_persist_gate ADR-201, test_bridge25238_sat_filter ADR-217, test_otd_loop_task_commands ADR-242, test_rtc_layout_check ADR-239). Er is geen vijfde gate-test.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Removed every task number from docs/manuals (EN and NL, 239 places). Most stood between brackets and are gone; 18 sentences (9 per language) were written again so that they still read well. docs/MANUAL.md is generated again, and build_manual.py no longer writes a task number in its first lines. ADR numbers and the numbers of the decision register stay. Evidence: a script compared every changed line word by word, and only task numbers and those sentences differ; a search for task numbers in the manuals finds 0. Tests: test_manual_generated, test_docs_no_em_dash and the other tests that read the manual are green, evaluate.py --quick 0 failed, 85 links without an error. Eight headings lost their number, so their link address changed; no link in the repo used the old ones. Not checked: links from outside the repo.
<!-- SECTION:FINAL_SUMMARY:END -->
