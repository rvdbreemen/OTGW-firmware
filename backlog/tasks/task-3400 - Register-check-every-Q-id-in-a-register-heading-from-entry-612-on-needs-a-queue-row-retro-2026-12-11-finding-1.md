---
id: TASK-3400
title: >-
  Register check: every Q-id in a register heading from entry 612 on needs a
  queue row (retro 2026-12-11 finding 1)
status: To Do
assignee: []
created_date: '2026-12-11T07:32:55Z'
labels:
  - tooling
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1334000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Retro 2026-12-11 finding 1: a 'never asked' claim reached Robert's ADR-332 decision DM because the open-questions queue had no row for 13 of the 17 Q-ids that appear in register headings from entry 612 on (all of Q-FOLLOW1 to 4, Q-HANDBACK1 to 4 and 6, Q-MINSP2a and b, Q-REL1, Q-START1b), and 'python scripts/sat_open_questions.py --check' only compares the generated Live queue with the table, never the table with the register. Change: extend the check so a Q-id in a register heading (entry 612 or higher only, to avoid old noise) without a table row fails it, and warn when a Proposed ADR keeps an unchecked OQn while a newer register entry names that ADR and OQn in its Task line. Measured by otgw-docs on 2026-12-11 on the live register at 196aaba: 11 ids from entries 612 and higher still have no row (Q-FOLLOW1 to 4, Q-HANDBACK1 to 4, Q-HANDBACK6, Q-REL1, Q-START1b), so the rows are part of this task. The register is private (submodule docs/sat/decisions): the public repo test fixtures are synthetic files with the same heading and row layout, never copies of register text. Owner: not assigned; touches scripts/ and tests/, so it needs a push slot from the coordinator. Origin: retro 2026-12-11 finding 1 (OTGW-field-data/_retro/2026-12-11.md).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 scripts/sat_open_questions.py --check also reads the register: for every heading '## N.' with N 612 or higher it collects the Q-ids (pattern Q-[A-Z0-9]+[a-z]?, so Q-MINSP2a and Q-MINSP2b are two ids) and exits 1, naming each id, when open-questions.md has no table row for it
- [ ] #2 Red then green on synthetic fixtures with the real layout: a fixture register with headings naming Q-ids and a fixture queue without their rows makes --check exit 1 and name all of them (run quoted on the unchanged script first: exit 0, which is the defect); the same fixtures with the rows added exit 0; an id of an entry below 612 without a row does not fail; tests/test_open_questions_status.py (or one new test file) holds the cases and runs green on its own
- [ ] #3 The 11 missing rows are added to docs/sat/decisions/open-questions.md as answered rows that cite the answering entry number only (Q-FOLLOW1 to 4, Q-HANDBACK1 to 4, Q-HANDBACK6, Q-REL1, Q-START1b), the Live queue and index are refreshed, and --check exits 0 on the live register; the register push precedes the pointer push
- [ ] #4 Warning, not failure: when a Proposed ADR has an unchecked OQn while a newer register entry names that ADR and OQn in its Task line, --check prints a WARN line naming ADR, OQ and entry; red on a synthetic pair that mimics ADR-332 OQ1 and OQ2 against entries 618 and 619, green once the OQ is ticked
- [ ] #5 The script header states the new check and its limit (entry 612 or higher); python evaluate.py --quick shows no new FAIL; no other script or test is changed
<!-- AC:END -->
