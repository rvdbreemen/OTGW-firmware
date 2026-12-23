---
id: TASK-3416
title: >-
  Done-gate: set ENFORCE = True in scripts/check_done_gate.py on 2026-12-16 if
  the warnings since the new waiver form show no form errors
status: Done
assignee:
  - '@claude'
created_date: '2026-12-11T13:48:08Z'
updated_date: '2026-12-23T20:07:32Z'
field_updated_at:
  content: '2026-12-23T20:07:32.222Z'
labels:
  - process
  - tooling
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1350000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive 14:30 on 2026-12-11 (question 22 of 23, answer batch relayed by the coordinator), picked 'B: op 16 december': the Done-gate (scripts/check_done_gate.py, WARN since 2026-12-09) is switched to refuse on 2026-12-16 after a week of WARN, as agreed with the coordinator. Switching on is one line: ENFORCE = True (check_done_gate.py, near the top; lines opened on origin/dev 3973d0c24). The waiver form changed on 2026-12-11 (TASK-3401: his words, 'for', and the text of the AC or the chosen option; a bare letter is enough), so the week that counts starts with the new form. Four open tasks would be refused their Done until they have such a line: TASK-1740 AC7, TASK-3210 AC4, TASK-3299 AC4 and TASK-3299.1 AC4. Risk that stays until then: for a week a task can still close with an open AC without his words. The ban on bypassing the hook stays.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Before the switch, TASK-1740 AC7, TASK-3210 AC4, TASK-3299 AC4 and TASK-3299.1 AC4 each have their rule line: a waiver line in the form of scripts/check_done_gate.py in Robert's words, or the evidence that ticks the AC
- [ ] #2 On 2026-12-16 the WARN output of the hook since the new waiver form is read and shows no form errors (a waiver that is quoted in the text but not standing as a line); with form errors the switch waits and a new date goes to Robert through the coordinator
- [ ] #3 ENFORCE = True is set in scripts/check_done_gate.py in one commit with a coordinator slot, the tests of the gate are green (including the run with OTGW_DONE_GATE=enforce), and the commit message and this task quote his answer
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-17, otgw-poc-dev (Claude Sonnet 5.5): scan of every task that went to Done on origin/dev (d0dfe26b7) since 2026-12-16 with the gate's own unwaived() and WAIVER_RE: 32 Done transitions, 20 with an open AC, 15 without a standing waiver line (14 in the housekeeping commits 0d14fe627 and 2a9a89e9b, 1 is TASK-3173 whose 15 lines carry 'as relayed by the coordinator' and so do not match the form). ENFORCE stays False (coordinator, 2026-12-17). AC1: the four old-form waiver lines (TASK-1740 AC7, TASK-3210 AC4, TASK-3299 AC4, TASK-3299.1 AC4) now each have a form-correct line (same quoted words, 'for' plus the AC text verbatim) and waived_acs() returns that AC for each. The 14 housekeeping closes are the coordinator's question to Robert; TASK-3173 lines are not reworded. AC2 and AC3 are not met and not ticked.

2026-12-19 otgw-docs, re-run of the scan on origin/dev tip 2e55bda83 with the gate's own unwaived() (a scratch script of the docs session, not committed): 76 task files went to Done in non-merge commits since 2026-12-16, 50 of them with an open AC at that moment, 1 without a standing waiver line: TASK-3173 (commit 6f811d769, 15 open ACs, the lines say 'as relayed by the coordinator' and do not match the form). The 14 housekeeping closes of the 2026-12-17 scan no longer show as unwaived. ENFORCE stays False (coordinator 2026-12-19). Not verified: the count is per Done transition in a commit, a task that went Done twice counts twice.

2026-12-22, re-run of the scan with the gate's own unwaived() and near_misses() on origin/dev c0e1f5017, from 2026-12-19 15:33 UTC (the end of the previous scan): 74 transitions to Done in non-merge commits, 8 with an open AC, 0 without a standing waiver line, 0 lines in a wrong form. AC1 ticked on the evidence of the 2026-12-17 note. AC2 stays open: TASK-3173 (6f811d769) was a form error in the window that started on 2026-12-11, so the new date is Robert's; the numbers since then support switching now. Not verified: the count is per commit, a task that went to Done twice counts twice.

2026-12-22, AC2, the whole window. The scan above started on 2026-12-19; AC2 asks for everything since the new waiver form (f40827473, 2026-12-11). Repeated with the gate's own details() over f40827473..9ff40aad4, non-merge commits, renames followed. The WARN output itself is not stored anywhere, so this recomputes it per commit. Up to 2e55bda83 (the 2026-12-19 scan): 123 transitions to Done, 65 with an open AC, 16 that enforce would have refused, plus 2 (TASK-2949, TASK-3427) that pass but also carry 3 lines each in a wrong form. After it: 83 transitions, 11 with an open AC, 0 refused, 0 wrong form. The 16: TASK-3434 (67b73573a, 2026-12-14), ten in 0d14fe627 and four in 2a9a89e9b (2026-12-16), and TASK-3173 (6f811d769, 2026-12-16, 15 lines that say 'as relayed by the coordinator'). None after 2026-12-16. So the reading is done and it did show form errors; by the text of AC2 the switch then waits for a date from Robert. That is question 19, which as first written named only the clean period since 2026-12-19; a correction is with the coordinator. AC2 is not ticked until Robert has answered with these numbers in view. Not verified: a task that went to Done twice counts twice.

2026-12-22 otgw-dev-2: Robert decided question 19 (interactive 09:41): "B. Blijven waarschuwen". ENFORCE stays False in scripts/check_done_gate.py; nothing in the code changes. Our advice was the other option (A, switch it on now). Follow-up question, same time: "Sluiten, eis 2 en 3 vervallen (Recommended)".

Waiver AC2 (Robert, interactive 09:41): "Sluiten, eis 2 en 3 vervallen (Recommended)" for "the WARN output is read and shows no form errors; with form errors the switch waits (lapses, the gate keeps warning)"

Waiver AC3 (Robert, interactive 09:41): "Sluiten, eis 2 en 3 vervallen (Recommended)" for "ENFORCE = True is set in scripts/check_done_gate.py in one commit (lapses, ENFORCE stays False)"
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed without the switch: Robert chose to keep the Done-gate as a warning (question 19, interactive 09:41: "B. Blijven waarschuwen") and to close this task ("Sluiten, eis 2 en 3 vervallen (Recommended)"). ENFORCE stays False in scripts/check_done_gate.py. Only the texts that promised a switch are changed: scripts/check_done_gate.py, .githooks/pre-commit, docs/guides/backlog-cli.md and the docstring of tests/test_done_gate.py.

AC1: met. The four tasks have a waiver line in the right form (note of 2026-12-17).

AC2: lapses. Full text: "On 2026-12-16 the WARN output of the hook since the new waiver form is read and shows no form errors (a waiver that is quoted in the text but not standing as a line); with form errors the switch waits and a new date goes to Robert through the coordinator". The output was read. Corrected on 2026-12-23: this said one form error. Over the whole window (f40827473..9ff40aad4, the second note of 2026-12-22) there were 16 closings that enforce would have refused: TASK-3434, ten in 0d14fe627, four in 2a9a89e9b and TASK-3173 (6f811d769). The last was on 2026-12-16. After 2e55bda83 (the scan of 2026-12-19) 83 tasks went to Done, 11 with an open AC, and none would have been refused.

AC3: lapses. Full text: "ENFORCE = True is set in scripts/check_done_gate.py in one commit with a coordinator slot, the tests of the gate are green (including the run with OTGW_DONE_GATE=enforce), and the commit message and this task quote his answer". The gate tests were run for the changed texts; the result is in the Final Summary of TASK-3464.

Risk that stays: the gate prints a warning and lets the commit pass, so a task can still reach Done with an open criterion without anybody noticing. Instead, the coordinator reads the warnings at every closing.

Follow-up task: none.
<!-- SECTION:FINAL_SUMMARY:END -->
