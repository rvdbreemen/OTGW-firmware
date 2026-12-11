---
id: TASK-3401
title: >-
  Done gate: accept the waiver form Robert really types, one-letter quote plus a
  for-text, integer AC numbers (retro 2026-12-11 finding 4)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-11T07:34:25Z'
updated_date: '2026-12-11T08:24:05Z'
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
- [x] #1 New waiver line form, accepted by WAIVER_RE and printed by the gate's report: Waiver AC<N> (Robert, DM <15 to 25 digits> | interactive HH:MM): "<his words, 1 or more characters>" for "<the waived AC text or the option text he chose, 10 or more characters>"; N is a plain integer only (a letter suffix such as AC5b does not match); straight and curly double quotes are accepted
- [x] #2 Red then green with the real lines as fixtures: the old regex rejects the TASK-3381 line and the TASK-3384 line and accepts a full-sentence waiver of TASK-3255 (run quoted first, on the unchanged script); the new regex accepts all three once they carry the for-text; negative cases that must still fail: no for-text, for-text under 10 characters, letter suffix on the AC number, DM id with fewer than 15 digits, a missing 'Robert,' author; the test file runs green on its own
- [x] #3 The rule for half an AC is written into the form's description: the line names the integer AC number, the waived half goes in the for-text, and the Final Summary states 'met in one half, waived in the other'; a test with such a line (an AC where one half is evidenced) is accepted
- [x] #4 The form is in docs/guides/backlog-cli.md and docs/guides/pr-checklist.md (git grep 'Waiver AC' finds it there), and a Final Summary points at the waiver line instead of repeating it
- [x] #5 In the same push the waiver lines of TASK-3381 (AC3) and TASK-3384 (AC5, the half named in the for-text) are rewritten in the new form, quoting Robert's own words unchanged and the option text from the DM; python scripts/check_done_gate.py reports both tasks green
- [x] #6 ENFORCE stays False until acceptance criteria 1 to 5 are on origin/dev; switching it to True is a separate decision of the coordinator and is not part of this task; python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-docs, evidence AC1 to AC4 (local, branch tooling/3401-waiver-form, commit f40827473 on top of origin/dev 2be95683d; not pushed yet). AC1: scripts/check_done_gate.py WAIVER_RE is now 'Waiver AC<digits> (Robert, DM <15 to 25 digits> | interactive HH:MM): <quote> for <for-text>' with 1 or more characters in the quote, 10 or more in the for-text, straight or curly quotes, integer AC number only; report() prints the new form. AC2 red first: on the unchanged script the old regex REJECTS the TASK-3381 line and the TASK-3384 line and accepts the TASK-3255 full-sentence line (quoted by running the old regex from git show HEAD:scripts/check_done_gate.py); the new tests on the unchanged script: 9 failed, 13 passed (7 of the 10 new cases in tests/test_done_gate_waiver_form.py, plus the 2 integration cases of tests/test_done_gate.py that now use the new form); after the change: python -m pytest -q tests/test_done_gate_waiver_form.py tests/test_done_gate.py gives 22 passed (10 new in 1.07 s alone, 22 together in 219.63 s). Negative cases covered: no for-text, for-text of 9 characters refused and 10 accepted, letter suffix AC5b, DM id of 14 and 26 digits refused and 15 and 25 accepted, author other than Robert, time 7:5, empty quote. AC3: the rule is in the script docstring, in docs/guides/backlog-cli.md (One half of an AC) and in docs/guides/pr-checklist.md; test test_a_line_that_waives_one_half_of_an_ac_names_the_ac_and_puts_the_half_in_the_for_text accepts such a line. AC4: git grep 'Waiver AC' -- docs/guides finds the form in backlog-cli.md and pr-checklist.md; backlog-cli.md says the Final Summary points at the waiver line instead of repeating it. AC5 local check (the push is still to come, so AC5 and AC6 are not ticked yet): unwaived() on the origin/dev text of TASK-3381 (AC3 open) gives [3] and of TASK-3384 (AC5 treated as open) gives [5]; with the rewritten lines both give []. The TASK-3381 line keeps Robert's quote A and interactive 22:32 unchanged and the for-text is the AC3 text; the TASK-3384 line keeps DM 1580814347352154134 and A, and the for-text names the in-app GitHub button half (5b), quotes option A of DM 1580734532427190394 (read back by me from the DM channel) and says the file chooser half is not waived. python evaluate.py --quick: exit 0, 104 passed, 0 warnings, 0 failed.

Old-form waiver lines left in other task files, scanned by otgw-docs on 2026-12-11 with the new regex over backlog/tasks/*.md (45 Waiver AC lines, 43 do not match the new form; most are the relayed 20:13 audit lines). Not Done, so they would fail at their Done once the gate enforces: TASK-1740 (To Do, AC7), TASK-3210 (In Review, AC4), TASK-3299 (To Do, AC4), TASK-3299.1 (To Do, AC4). Their owners convert the lines when the task goes to Done; I do not edit task files of lanes in flight (coordinator order). Done, not affected because the gate only checks the transition to Done: TASK-1980, 3107, 3119, 3141, 3167, 3168, 3255, 3276, 3328. TASK-3381 and TASK-3384 were on the first list of 15 and are converted in this push, so 4 plus 9, not 5 plus 10.

ENFORCE stays False. Switching it to True is Robert's decision (a DM item through the coordinator), not part of this task. What he should know when he decides: with the gate on, the four not-Done tasks above refuse their Done commit until their waiver line has the for-text, and a bare 'A' as the quote is accepted only with that for-text.

Known fragility of the existing integration test, from the coordinator's own runs (2026-12-11): tests/test_done_gate.py decodes the stderr of the child process with the locale encoding (subprocess text=True without an encoding), so under 'python -X utf8' without the environment variable one case (test_warn_mode_prints_the_same_list_and_lets_the_commit_through) failed with stderr None (a cp1252 byte in the child output); the same case passes under PYTHONUTF8=1, which scripts/run_tests.py sets, so the official gate is fine. Not changed here: the new form added no non-ASCII text to the gate output (the report line is ASCII). Without UTF-8 mode the two files give 22 passed (coordinator 235 s, mine 219.63 s).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done 2026-12-11, otgw-docs. Pushed to origin/dev as f586a9704 (commits f40827473 and f586a9704 on 2be95683d; ls-remote read back f586a97, git cherry 0, 8 files +137/-24, 0 added dashes, no src, no gitlink); the coordinator checked the diff and ran both test files (22 passed). AC1: scripts/check_done_gate.py WAIVER_RE and report() carry the form 'Waiver AC<N> (Robert, DM <15 to 25 digits> | interactive HH:MM): "<his words, 1+ chars>" for "<10+ chars>"', integer N, straight or curly quotes. AC2: red first, old regex on the real lines rejects TASK-3381 and TASK-3384 and accepts TASK-3255; the new tests on the unchanged script gave 9 failed and 13 passed; after the change 22 passed (tests/test_done_gate_waiver_form.py 10, tests/test_done_gate.py 12), all listed negative cases included. AC3: the half-AC rule is in the script docstring and docs/guides/backlog-cli.md, and a test accepts such a line. AC4: git grep 'Waiver AC' -- docs/guides finds the form in backlog-cli.md and pr-checklist.md. AC5: the TASK-3381 (AC3) and TASK-3384 (AC5, in-app button half named in the for-text) lines are in the new form in the same push, Robert's quote and ids unchanged; checked with the gate's own unwaived() on the origin/dev text before ([3] and [5]) and on the rewritten files after ([] and []); NOT run as a staged commit through the hook, because neither task goes to Done in a commit now (3381 is Done already, 3384 has AC5 ticked). AC6: ENFORCE = False in scripts/check_done_gate.py:36 after the push; the flip is Robert's decision (a DM item through the coordinator, not part of this task); python evaluate.py --quick exit 0, 104 passed, 0 warnings, 0 failed. Not verified: the gate in the real pre-commit hook with a new-form line in a task that goes to Done (covered by the 12 integration cases of tests/test_done_gate.py, which run the real hook in a scratch repo); the four not-Done tasks with old-form lines (TASK-1740, 3210, 3299, 3299.1) were left to their owners; the nine Done tasks with old lines are not checked by the gate. No waiver, no open AC.
<!-- SECTION:FINAL_SUMMARY:END -->
