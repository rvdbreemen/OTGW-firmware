---
id: TASK-3416
title: >-
  Done-gate: set ENFORCE = True in scripts/check_done_gate.py on 2026-12-16 if
  the warnings since the new waiver form show no form errors
status: To Do
assignee: []
created_date: '2026-12-11T13:48:08Z'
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
- [ ] #1 Before the switch, TASK-1740 AC7, TASK-3210 AC4, TASK-3299 AC4 and TASK-3299.1 AC4 each have their rule line: a waiver line in the form of scripts/check_done_gate.py in Robert's words, or the evidence that ticks the AC
- [ ] #2 On 2026-12-16 the WARN output of the hook since the new waiver form is read and shows no form errors (a waiver that is quoted in the text but not standing as a line); with form errors the switch waits and a new date goes to Robert through the coordinator
- [ ] #3 ENFORCE = True is set in scripts/check_done_gate.py in one commit with a coordinator slot, the tests of the gate are green (including the run with OTGW_DONE_GATE=enforce), and the commit message and this task quote his answer
<!-- AC:END -->
