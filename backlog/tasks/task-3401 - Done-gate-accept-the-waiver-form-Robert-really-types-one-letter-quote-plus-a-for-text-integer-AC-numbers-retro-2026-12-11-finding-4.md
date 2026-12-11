---
id: TASK-3401
title: >-
  Done gate: accept the waiver form Robert really types, one-letter quote plus a
  for-text, integer AC numbers (retro 2026-12-11 finding 4)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-11T07:34:25Z'
updated_date: '2026-12-11T07:44:41Z'
labels:
  - tooling
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1335000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Retro 2026-12-11 finding 4: scripts/check_done_gate.py WAIVER_RE (line 37) needs 'Waiver AC<digits> (Robert, DM <15 to 25 digits> | interactive HH:MM): "<3 or more characters>"'. Robert answers option DMs with one letter, so TASK-3381 'Waiver AC3 (Robert, interactive 22:32): "A"' and TASK-3384 'Waiver AC5b (Robert, DM 1580814347352154134): "A"' do not match (one-letter quote, letter suffix), while the CLAUDE.md rule asks for the waived AC text, the risk and a follow-up id, which the gate does not check and a bare 'A' does not say. The form is printed only at commit time, not in CLAUDE.md, the skills or docs/guides/pr-checklist.md. ENFORCE is False (WARN since 2026-12-09); switching it on now would refuse the legitimate waivers of TASK-3381 and TASK-3384. Decisions of the coordinator on 2026-12-11: the waiver line names the plain integer AC number; TASK-3384 has six ACs in the file and the real-path AC is #5, so its line becomes AC5 ('5a' and '5b' exist only in a plan note and in the DM, not in the file); when a waiver covers one half of an AC, the line names the AC, the half goes in the for-text, and the Final Summary says met in one half, waived in the other. Owner: not assigned; touches scripts/, tests/ and docs/, so it needs a push slot from the coordinator. Origin: retro 2026-12-11 finding 4 (OTGW-field-data/_retro/2026-12-11.md).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 New waiver line form, accepted by WAIVER_RE and printed by the gate's report: Waiver AC<N> (Robert, DM <15 to 25 digits> | interactive HH:MM): "<his words, 1 or more characters>" for "<the waived AC text or the option text he chose, 10 or more characters>"; N is a plain integer only (a letter suffix such as AC5b does not match); straight and curly double quotes are accepted
- [ ] #2 Red then green with the real lines as fixtures: the old regex rejects the TASK-3381 line and the TASK-3384 line and accepts a full-sentence waiver of TASK-3255 (run quoted first, on the unchanged script); the new regex accepts all three once they carry the for-text; negative cases that must still fail: no for-text, for-text under 10 characters, letter suffix on the AC number, DM id with fewer than 15 digits, a missing 'Robert,' author; the test file runs green on its own
- [ ] #3 The rule for half an AC is written into the form's description: the line names the integer AC number, the waived half goes in the for-text, and the Final Summary states 'met in one half, waived in the other'; a test with such a line (an AC where one half is evidenced) is accepted
- [ ] #4 The form is in docs/guides/backlog-cli.md and docs/guides/pr-checklist.md (git grep 'Waiver AC' finds it there), and a Final Summary points at the waiver line instead of repeating it
- [ ] #5 In the same push the waiver lines of TASK-3381 (AC3) and TASK-3384 (AC5, the half named in the for-text) are rewritten in the new form, quoting Robert's own words unchanged and the option text from the DM; python scripts/check_done_gate.py reports both tasks green
- [ ] #6 ENFORCE stays False until acceptance criteria 1 to 5 are on origin/dev; switching it to True is a separate decision of the coordinator and is not part of this task; python evaluate.py --quick shows no new FAIL
<!-- AC:END -->
