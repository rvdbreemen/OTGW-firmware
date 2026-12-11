---
id: TASK-3400
title: >-
  Register check: every Q-id in a register heading from entry 612 on needs a
  queue row (retro 2026-12-11 finding 1)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-11T07:32:55Z'
updated_date: '2026-12-11T07:48:57Z'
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
- [x] #1 scripts/sat_open_questions.py --check also reads the register: for every heading '## N.' with N 612 or higher it collects the Q-ids (pattern Q-[A-Z0-9]+[a-z]?, so Q-MINSP2a and Q-MINSP2b are two ids) and exits 1, naming each id, when open-questions.md has no table row for it
- [x] #2 Red then green on synthetic fixtures with the real layout: a fixture register with headings naming Q-ids and a fixture queue without their rows makes --check exit 1 and name all of them (run quoted on the unchanged script first: exit 0, which is the defect); the same fixtures with the rows added exit 0; an id of an entry below 612 without a row does not fail; tests/test_open_questions_status.py (or one new test file) holds the cases and runs green on its own
- [x] #3 The 11 missing rows are added to docs/sat/decisions/open-questions.md as answered rows that cite the answering entry number only (Q-FOLLOW1 to 4, Q-HANDBACK1 to 4, Q-HANDBACK6, Q-REL1, Q-START1b), the Live queue and index are refreshed, and --check exits 0 on the live register; the register push precedes the pointer push
- [x] #4 Warning, not failure: when a Proposed ADR has an unchecked OQn while a newer register entry names that ADR and OQn in its Task line, --check prints a WARN line naming ADR, OQ and entry; red on a synthetic pair that mimics ADR-332 OQ1 and OQ2 against entries 618 and 619, green once the OQ is ticked
- [x] #5 The script header states the new check and its limit (entry 612 or higher); python evaluate.py --quick shows no new FAIL; no other script or test is changed
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-docs, red first: tests/test_open_questions_register_gate.py (8 cases, synthetic files with the real layout, each copies the real script into a temp repo root and runs its --check) on the UNCHANGED script: 3 failed (id without row exits 0; suffix variant Q-MINSP2b without row exits 0; Proposed ADR with unchecked OQ1/OQ2 gives no warning), 5 passed (negative and compatibility cases). After the change: 8 passed (python -m pytest -q tests/test_open_questions_register_gate.py). tests/test_open_questions_status.py: 14 passed. python evaluate.py --quick: exit 0, 104 passed, 0 warnings, 0 failed.

Same script on the REAL register, run in a temp root, no file of the repo touched: register as pushed at 196aaba (queue without the new rows) exits 1 and names exactly 11 ids with their entries: Q-FOLLOW1 (612), Q-FOLLOW2 (614), Q-FOLLOW3 (616), Q-FOLLOW4 (617), Q-HANDBACK2 (620), Q-HANDBACK3 (621), Q-START1b (622), Q-HANDBACK1 (624), Q-HANDBACK4 (626), Q-REL1 (627), Q-HANDBACK6 (628). With the 11 rows added (register commit 85b294f, local, not pushed yet): exit 0, 'Live queue is current'. The 11 rows were written from the entry bodies (answer letter, question post id and answer message id read from each entry, not re-read against Discord); entry 612 records no answer message id and its row says so.

Limit seen on the real register: the ADR warning prints 'ADR-332 OQ1 is unchecked in the Proposed ADR but register entry 618 names it in its Task line'. OQ1 really is still open (entry 618 is free text without an option letter), so the warning is a reminder to look, not proof; the script header says so. AC3 (rows in the register and green on the live register) stays open until the register push and the pointer bump are on origin/dev.

2026-12-11 otgw-docs, AC3 evidence: register commit 85b294f (11 answered rows, one file, 11 insertions) pushed to OTGW-sat-decisions main, ls-remote read back = 85b294f, cherry 0, register tip before = 196aaba. In the superproject worktree with the gitlink docs/sat/decisions at 85b294f: python scripts/sat_open_questions.py --check prints one WARN (ADR-332 OQ1, see the limit above) and 'Live queue is current', exit 0 (was exit 1 naming 11 ids at 196aaba); python -m pytest -q tests/test_open_questions_status.py tests/test_open_questions_register_gate.py: 22 passed. Coordinator checked the register diff 196aaba..85b294f (11 added rows, answer times equal the times encoded in their Discord ids for 10 of them; Q-FOLLOW1 has no answer id).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done 2026-12-11, otgw-docs. Code: scripts/sat_open_questions.py (register_problems, adr_oq_warnings, main --check) and tests/test_open_questions_register_gate.py, on origin/dev as 6753c5a14 together with the register pointer 85b294f. AC1: --check reads sergeant-d-corrections.md next to the queue, collects Q-ids from headings of entries 612 and higher (Q-[A-Z0-9]+[a-z]?, suffix variants are separate ids) and exits 1 naming each id without a table row. AC2 red then green: tests/test_open_questions_register_gate.py, 8 cases on synthetic files with the real layout; on the unchanged script 3 failed and 5 passed, after the change 8 passed (notes of 2026-12-11); on the real register in a temp root: at 196aaba exit 1 naming exactly 11 ids, with the 11 rows exit 0. AC3: 11 answered rows added in register commit 85b294f (ls-remote read back), real check green in the worktree with the gitlink at 85b294f, 22 tests passed. AC4: the ADR warning is stderr only (exit code unchanged); red on a synthetic pair that mimics ADR-332 OQ1/OQ2 against entry 618, green once ticked; limit: it also fires on ADR-332 OQ1 for real, because entry 618 names it without answering it, and the script header says a warning is a reminder, not proof. AC5: script header documents the check and its limit; evaluate.py --quick exit 0 (104 passed, 0 failed); no other script or test changed. Not verified: nothing calls --check automatically (no hook, no CI), so the check protects only whoever runs it; wiring it into a hook is a separate decision. No waiver, no open AC.
<!-- SECTION:FINAL_SUMMARY:END -->
