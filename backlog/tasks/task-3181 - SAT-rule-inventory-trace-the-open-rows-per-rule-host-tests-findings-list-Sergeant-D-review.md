---
id: TASK-3181
title: >-
  SAT rule inventory: trace the open rows, per-rule host tests, findings list,
  Sergeant D review
status: To Do
assignee:
  - '@otgw-docs'
created_date: '2026-12-02T05:59:00Z'
updated_date: '2026-12-07T03:42:59Z'
labels:
  - sat
milestone: 2.1.0
dependencies: []
ordinal: 1212000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Remainder of TASK-3037 (closed for the inventory by Robert, CLI, 2026-12-02, relayed by the coordinator). The inventory docs/sat/sat-msgid-inventory.md exists; 14 rows are still marked 'not traced'. Branch rule from the notes of TASK-3037 (Robert, #dev-sat-mqtt, 2026-11-22: 'this is a separate branch for now'): code for the ID25 and flame principle goes on one branch off origin/dev; merging it into dev needs Robert's explicit yes. Docs and the inventory stay on dev.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every row of docs/sat/sat-msgid-inventory.md is traced with file:line on the then current origin/dev (none marked 'not traced')
- [ ] #2 The inventory is a reference document of how SAT works per rule: inputs, outputs, source entry and file:line, checked against docs/sat/sergeant-d-corrections.md
- [ ] #3 Per rule a host test that calls the real code and goes red when the rule is broken
- [ ] #4 Findings listed: rules without a register entry and entries without a rule
- [ ] #5 Sergeant D reviews the document and his answers are recorded as register entries
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-06 23:4x otgw-docs, triage. Verdict KEEP, 2.1.0, 0 of 5 ACs ticked. Fact: docs/sat/sat-msgid-inventory.md on origin/dev 5ebc5caa2 still has 14 rows containing 'not traced' (grep -c -i, counts lines). Order of work when it starts: AC1 and AC2 and AC4 are docs work in my lane (trace with file:line, check against the register by entry number); AC3 needs one host test per rule (otgw-dev); AC5 needs Sergeant D to review the document, and that goes through BlueFlame only (one voice, one question per message, plain words, release scope named), with each answer recorded as a register entry before any change. The ID25 and flame code stays on its own branch and merging it into dev needs Robert's explicit yes (hard stop, per the task text). Nothing started.

2026-12-07 04:5x otgw-docs: AC1 second pass done in docs/sat/sat-msgid-inventory.md (new section 'Traced rows', origin/dev 39d0ee46b): the 13 rows that said 'not traced' were traced by one reader each with file:line, then a second reader opened every cited line and tried to refute it. Second reader result: 7 confirmed with additions, 6 corrected (PWM schedule, boiler fault skip, outside temperature, curve self-tune, thermal learning, zone PIDs); the table is the merged result and the bullets under it list each correction. The old table rows now point to the new section instead of stale lines.

AC1 stays open on purpose: a few sub-points are still written 'not traced' in the new section where neither reader reached them (for example satApplyContinuous, satChEnableDecide and satCycleCheckPwmExits inside the PWM schedule row, stale-ID17 reset elsewhere, what SATcontrol.ino:6353 holds now). Source column lists only entry numbers named in code comments; the check against the register is AC2 and AC4 and not done. Test run: tests/test_docs_no_em_dash.py OK (2 tests), no em or en dash in the file. Not pushed: waiting for a coordinator docs slot.
<!-- SECTION:NOTES:END -->
