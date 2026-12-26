---
id: TASK-3861
title: >-
  Web UI: the beta notice on the SAT page follows the language, and the
  simulation question does not take the keyboard
status: To Do
assignee: []
created_date: '2026-12-25T14:18:57Z'
updated_date: '2026-12-26T08:56:13Z'
field_updated_at:
  content: '2026-12-26T08:56:13.428Z'
labels:
  - bug
  - web-ui
milestone: 2.0.1
dependencies: []
priority: medium
ordinal: 3817000
workflow_history:
  - at: '2026-12-25T14:19:00Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-25, asked at 14:55 and answered by 15:17, exact minute not recorded: "Na RC3 (Recommended)", on the two faults N1 and N2 of the UX check. So this task starts after RC3.

N1. The beta notice on the SAT page keeps the language of the moment it was made. After a change of language the page changes and the notice does not. It can also be in English on a Dutch page, when the page is opened before the language file is in. Cause: syncSatBetaNotice() in v2.js fills the text once and is not in the list of i18nRerender(). Only beta builds show this notice.

N2. The question "Enable simulation" can appear at any moment and takes the keyboard, with the focus on Enable. It comes some seconds after the start, on a gateway with a PIC and nothing connected. The next Enter, meant for something else, would then switch the simulation on. Enter itself was not pressed in the test.

Both were seen on a real gateway with 2.0.0-beta.883, in Chrome and in Firefox. Source: OTGW-field-data/_comms/ux/review_3795_3819_3822_3823_real_883_2026-12-25.md, part "New".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 N1: after a change of language the beta notice is in the new language.
- [ ] #2 N1: when the language file arrives late, the beta notice is shown in that language.
- [ ] #3 N1: a beta notice that was closed stays closed.
- [ ] #4 N2: when the simulation question opens, the focus is on No.
- [ ] #5 N2: after the question is closed, the focus is on the control that had it before.
- [ ] #6 A page test for N1 and one for N2 are red on the old page and green on the new one.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst".
<!-- SECTION:NOTES:END -->
