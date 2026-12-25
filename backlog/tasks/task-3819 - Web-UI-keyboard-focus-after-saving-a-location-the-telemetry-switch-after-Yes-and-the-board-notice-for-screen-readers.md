---
id: TASK-3819
title: >-
  Web UI: keyboard focus after saving a location, the telemetry switch after
  Yes, and the board notice for screen readers
status: In Review
assignee:
  - '@otgw-webui'
created_date: '2026-12-24T12:01:54Z'
updated_date: '2026-12-25T13:42:53Z'
field_updated_at:
  status: '2026-12-25T08:52:56.660Z'
  assignee: '2026-12-24T12:06:13.258Z'
  content: '2026-12-25T13:42:53.428Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 3775000
workflow_history:
  - at: '2026-12-24T12:01:55Z'
    status: To Do
  - at: '2026-12-24T12:06:13Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T08:52:56Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4, 5, 6, 7]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Focus and screen reader remainders of TASK-3342 and TASK-3525. Source: the ux review of f2259bc55, last part of OTGW-field-data/_comms/ux/ux_review_3342_3525_2026-12-22.md (7 points). Four points are open: the keyboard focus after a failed save, the focus after a save in the setup wizard, the telemetry switch after a consent Yes, and the board notice linked to its select. Checked by reading data/v2.js of eab86695c (beta.835). Nothing was run.

Robert, interactive in the coordinator session, 12:58 on 2026-12-24: "Ja, in 2.0.0".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 After a failed save or a failed opt-out in the location dialog the focus is on "Try again" (now on the title: `.loc-warn button` matches nothing, v2.js:10155).
- [x] #2 After a save in the setup wizard the focus is on a visible control, never on the page body (the saved view has no control, v2.js:10124).
- [x] #3 After Yes in the consent dialog the visible Remote telemetry switch is on and disabled at once, also when a health answer redrew the card while the dialog was open (v2.js:11453, the old switch is the one that changes).
- [x] #4 When the board notice is shown, the Hardware board select names it in aria-describedby (v2.js:2598, :6287).
- [x] #5 Each of 1 to 4, 6 and 7 has a page test that is red on the code before the change.
- [x] #6 After the answer on a Remote telemetry choice (Yes accepted, Yes refused, or switched off) the keyboard focus is on the switch again, unless the user went to another control.
- [x] #7 After a save, Cancel or an opt-out in the dialog of the Location card the keyboard focus is on the button of that card.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24 otgw-webui: code and page test (tests/webui/focus-switch-notice-3819.test.mjs) are in beta.841 on lane/webui-841. Written, NOT RUN yet: only node --check. The runs on the new and the old page follow after RC2.

AC6 and AC7 are new. Robert, interactive in the coordinator session, 14:16 on 2026-12-24: "Ja, in 2.0.0 (Recommended)", for two extra criteria about the lost keyboard focus, only if a measurement shows the fault. otgw-ux-designer measured it on a simulated gateway (OTGW-field-data/_comms/ux/review_3819_634dae971_2026-12-24.md, F1 and F2); it is also in beta.835. The setup wizard (F3) is TASK-3830.

AC5, AC6 and AC7: sharper text from otgw-webui, 2026-12-24 19:29, for the same two criteria that Robert approved at 14:16. The page test for AC6 and AC7 is now part of AC5.

2026-12-24, otgw-webui, beta.867: criteria 6 and 7. focus-switch-notice-3819.test.mjs 14 of 14 on the new page, 6 red on the page of RC3. On a copy of the new page without only the two lines for Cancel, the Cancel and opt-out cases are red. Results: OTGW-field-data/_builds/artifacts-b2b/tests-867/result.txt.

2026-12-25 otgw-docs, evidence from otgw-webui, on dev with beta.867 (5a890f661):
- #1 "After a failed save or a failed opt-out": cases A1 and A2 green; red on the page before beta.841.
- #2 "After a save in the setup wizard": case A3 green; red on the page before beta.841.
- #3 "After Yes in the consent dialog": case A4 green; red on the page before beta.841.
- #4 "When the board notice is shown": case A6 green; red on the page before beta.841.
- #5 "Each of 1 to 4, 6 and 7 has a page test": see the other lines.
- #6 "After the answer on a Remote telemetry choice": three F1 cases green, all three red on the page of RC3; the fourth case (the user went to another control, the focus stays there) is green on both.
- #7 "After a save, Cancel or an opt-out": three F2 cases green, all three red on the page of RC3.

Evidence: OTGW-field-data/_builds/artifacts-b2b/tests-841/old-3819.log (13:46, 5 of 7 red) and new-3819.log; tests-867/new-focus-2.log, old-focus-2.log, nocancel-focus.log

Not verified: a real screen reader, Firefox, Safari, a real gateway.

2026-12-25: public in 2.0.0-beta.883 (release commit 8b68c09f1, published 11:25). Change: 5a890f661, made as 2.0.0-beta.867.

2026-12-25, otgw-ux-designer: keyboard pass on a real gateway (.63, 2.0.0-beta.883+240132f) in Chrome and Firefox. The focus is right in all cases of criteria 1, 2, 3, 6 and 7. The saves were answered in the browser. The board notice was made to appear in the browser, because this unit has a PIC; the accessibility tree of Chrome reads it as part of the description. Not checked: a real screen reader, Safari. A 10 minute list for a screen reader is in the review.

One loss, from the same review: once in 5 runs, on the simulated gateway in Chrome and not on the unit, the focus was on the page body 0.4 s after No on the telemetry choice. That touches #6. Probable cause, not proven: the Settings page is drawn again when the board is recognised in the first seconds.

Source: OTGW-field-data/_comms/ux/review_3795_3819_3822_3823_real_883_2026-12-25.md, evidence in _comms/ux/real-883-2026-12-25/. This is not a field signal for the Done rule.
<!-- SECTION:NOTES:END -->
