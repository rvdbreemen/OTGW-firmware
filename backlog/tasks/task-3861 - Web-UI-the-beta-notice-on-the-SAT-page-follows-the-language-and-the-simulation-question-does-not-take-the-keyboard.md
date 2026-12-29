---
id: TASK-3861
title: >-
  Web UI: the beta notice on the SAT page follows the language, and the
  simulation question does not take the keyboard
status: Done
assignee: []
created_date: '2026-12-25T14:18:57Z'
updated_date: '2026-12-29T20:32:49Z'
field_updated_at:
  content: '2026-12-29T20:32:49.882Z'
  status: '2026-12-29T20:32:49.882Z'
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
  - at: '2026-12-29T20:32:49Z'
    from: To Do
    status: Done
    checked: {ac: [1, 2, 3, 4, 5, 6]}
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
- [x] #1 N1: after a change of language the beta notice is in the new language.
- [x] #2 N1: when the language file arrives late, the beta notice is shown in that language.
- [x] #3 N1: a beta notice that was closed stays closed.
- [x] #4 N2: when the simulation question opens, the focus is on No.
- [x] #5 N2: after the question is closed, the focus is on the control that had it before.
- [x] #6 A page test for N1 and one for N2 are red on the old page and green on the new one.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst".

2026-12-29 otgw-docs: fix merged to dev 00c799e0c (beta.1055; the SAT beta notice follows the language and the simulation question keeps focus). tests/webui/sat-beta-notice-language-sim-3861.test.mjs red 2/2 -> green 2/2 (N1: beta notice follows the language, a late language pack and a closed notice; N2: simulation question opens on No and gives the keyboard back); regression group 48/48 + 12/12. AC1-AC6 ticked.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done 2026-12-29: fix in 00c799e0c (beta.1055); sat-beta-notice-language-sim-3861.test.mjs red 2/2 -> green 2/2 covers N1 (AC1-AC3) and N2 (AC4-AC5) and AC6.
<!-- SECTION:FINAL_SUMMARY:END -->
