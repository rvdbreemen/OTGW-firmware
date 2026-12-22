---
id: TASK-3669
title: >-
  Binding ADRs and drift tests in CI: run the declarative ADR judge and the
  instruction tests on GitHub too
status: Done
assignee: []
created_date: '2026-12-21T23:24:58Z'
updated_date: '2026-12-22T00:17:17Z'
labels:
  - ci
  - adr
  - agentic
milestone: 2.0.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: medium
ordinal: 3655000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
CLAUDE.md says that a pattern-level ADR names its CI gate. Ten Accepted ADRs have binding: true (088, 091, 097, 101, 146, 177, 201, 217, 239, 242); ADR-122 and ADR-124 also carry the flag but are Superseded. CI covers four of the ten through evaluate.py: 088, 091, 097 and 146. ADR-101 and ADR-177 depend on adr-judge in the pre-commit hook, which skips itself with a message when the plugin is not in the cache (seen on 2026-12-22 in a cloud checkout). ADR-201, 217, 239 and 242 depend on a local test run or build. Of the Python test files CI runs one by name, tests/test_adr_governance.py, and adr-governance.yml does not start when CLAUDE.md, AGENTS.md or the Copilot instructions change. TASK-3463 looks at the whole suite in CI; this task is the small part that does not have to wait for it.

Robert decides. Options:
A. Also in CI, first as a warning. The first run can show old violations.
B. Local only, as now. A machine without the plugin skips the judge.
C. Change the binding status to what really runs. Honest, but it weakens the rules on MQTT and the PIC byte stream.

Recommendation: A. push-hygiene.yml shows that the same check locally and in CI works.

The label needs-maintainer-ok keeps the auto-advance away from this task until he has chosen.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F12) and chapter 14 (P3, question 3). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Robert's choice is quoted in the notes
- [x] #2 With option A: a workflow runs on a change of CLAUDE.md, AGENTS.md, .github/copilot-instructions.md, .claude/rules/** and docs/adr/** and runs test_agent_core_block, test_sat_ground_truth_block, test_claude_md_core, test_adr_governance and the tests named in the gate field of ADR-201, 217, 239 and 242
- [x] #3 The declarative rules of ADR-101 and ADR-177 run in CI from bin/adr-judge, without a plugin cache and without the LLM part
- [x] #4 One red run on a throwaway branch and one green run, both URLs in the notes
- [x] #5 The binding flag of the two Superseded ADRs is removed, or the notes say why it stays
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22: found while checking these commits: adr-judge (plugin 0.61.1 or newer) ignores the Enforcement block of ADR-163 (web asset cache control, Accepted, not binding) because it has the unknown keys version and rules. It prints a notice and exits 0, so this rule is not enforced at all. Fix the block, or remove it, when the judge goes to CI, and let CI fail on an ignored block.

AC2: .github/workflows/instruction-gates.yml runs scripts/ci_instruction_gates.py, which reads the tests from the gate field of the binding ADRs (201, 217, 239, 242) and runs the five instruction tests. AC3: the declarative rules run from bin/adr-judge without plugin and without LLM; a violation is a warning (JUDGE_BLOCKS), an unreadable rule block fails. ADR-163 had such a block and is repaired: a planted violation is now found. AC5: ADR-122 and ADR-124 carry binding: false. AC4: see the notes for the two run URLs.

Robert, interactive in a Cowork session, 2026-12-22 (read between 00:43 and 00:46): "Voer uit zoals jij voorstelt." He answered a table that named this choice: F12 A, in CI too, first as a warning.

AC4: red run on the throwaway branch ci/instruction-gates-red (a changed AGENT-CORE line and a planted ADR-163 violation): https://github.com/rvdbreemen/OTGW-firmware/actions/runs/50932945065 failure. Green run on dev, commit 0db11d332: https://github.com/rvdbreemen/OTGW-firmware/actions/runs/50932927261 success. The branch is deleted. The red commit was made and pushed with --no-verify, on purpose, because its violations would have been refused.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: see the notes. AC2: .github/workflows/instruction-gates.yml runs scripts/ci_instruction_gates.py, which reads the tests from the gate field of the binding ADRs (201, 217, 239, 242) and runs the five instruction tests. AC3: the declarative rules run from bin/adr-judge without plugin and without LLM; a violation is a warning (JUDGE_BLOCKS), an unreadable rule block fails, and a push too large for the judge gives a warning instead of a silent pass. ADR-163 had an unreadable block and is repaired: a planted violation is found. AC4: both run URLs are in the notes. AC5: ADR-122 and ADR-124 carry binding: false.
<!-- SECTION:FINAL_SUMMARY:END -->
