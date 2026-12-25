---
id: TASK-3867
title: docs/sat/firmware-sat-spec.md describes the SAT code of today
status: To Do
assignee: []
created_date: '2026-12-25T19:14:40Z'
updated_date: '2026-12-25T19:39:43Z'
field_updated_at:
  content: '2026-12-25T19:39:43.034Z'
labels:
  - sat
  - docs
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3823000
workflow_history:
  - at: '2026-12-25T19:14:44Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
docs/sat/firmware-sat-spec.md says at the top that it describes commit 51df6b486 (2.0.0-alpha.455). Later changes were added piece by piece, so the text and its citations no longer belong to one version of the code.

Order of Robert, 2026-12-25, about 20:11, as passed on by the coordinator (not a literal quote): bring the document up to date with the firmware of today; this firmware is leading, others follow.

How:
- The code is 3e6b7e4b6 on dev (2.0.0-beta.895).
- The coordinator has the sections rewritten and checked. otgw-docs lands the file: tests, commit, push slot.
- The document describes what the code does. A difference between the code and a recorded decision is listed in the notes of this task and goes to the coordinator. It is not smoothed over in the text.
- No firmware change in this task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every section of docs/sat/firmware-sat-spec.md is checked against commit 3e6b7e4b6; each statement about behaviour has a file:line citation that points to the right place in that commit, and the header of the document names this commit and version
- [ ] #2 A second reader, who did not write the section, has checked every section against the code; the notes name per section what was found and what was changed
- [ ] #3 The document describes only what is in the code: settings, topics and functions that no longer exist are removed or named as removed
- [ ] #4 The decision register is cited by entry number only; no text of the register is in the document
- [ ] #5 The SAT tests pass with the new file, tests/test_sat_ch_signals.py, tests/test_sat_ground_truth_block.py and tests/test_sat_rest_contract_1496.py included, and evaluate.py --quick shows no new FAIL
- [ ] #6 After RC3 a second round covers the SAT changes of the builds after beta.895 up to and including 933; the header then names the new commit
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 otgw-docs, the order in Robert's own words, typed at 20:11: "Er is een specificatie van SAT in de documentatie. Kijk naar de huidige firmware implementatie en update de documentatie die je hebt in vorm van de specificatie. Kortom, het wordt tijd om de specificatie bij te werken naar de laatste stand van zaken. Deze firmware is de bleeding edge. Alle andere volgen." Scope by the coordinator, 20:15: only firmware-sat-spec.md.
<!-- SECTION:NOTES:END -->
