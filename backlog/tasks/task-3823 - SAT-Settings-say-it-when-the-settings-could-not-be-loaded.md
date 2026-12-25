---
id: TASK-3823
title: 'SAT Settings: say it when the settings could not be loaded'
status: In Review
assignee:
  - '@otgw-webui'
created_date: '2026-12-24T13:26:50Z'
updated_date: '2026-12-25T13:42:51Z'
field_updated_at:
  status: '2026-12-25T08:53:01.351Z'
  content: '2026-12-25T13:42:51.929Z'
labels:
  - webui
milestone: 2.0.0
dependencies:
  - TASK-3822
priority: low
ordinal: 3779000
workflow_history:
  - at: '2026-12-24T13:26:54Z'
    status: To Do
  - at: '2026-12-24T22:16:13Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T08:53:01Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The SAT Settings tab shows the same data as the Settings page: one request, up to 5 tries. When all tries fail, the tab stays empty or keeps the old values, without a message. TASK-3822 repairs this for the Settings page only. On the SAT page a user can only ask again by opening the Settings page or reloading the page: opening the SAT page does not ask for the settings again (v2.js, showPage). Read in the code at eab86695c, not tested; nobody has reported it. Robert, interactive in the coordinator session, read back 14:24 on 2026-12-24: "Ja, in 2.0.0".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 After the last failed try the SAT Settings tab shows the same message as the Settings page, in all languages of the page.
- [x] #2 The user can ask again from the SAT page itself, without going to the Settings page.
- [x] #3 Values that were already shown and unsaved edits stay.
- [x] #4 A page test is red on the old page and green on the new one.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24, otgw-webui, beta.867: SAT Settings shows the same message, with Try again on the SAT page itself. Cases M1 to M3 of settings-load-failed-3822.test.mjs, green on the new page and red on the page of RC3. Results: OTGW-field-data/_builds/artifacts-b2b/tests-867/result.txt.

2026-12-25 otgw-docs, evidence from otgw-webui, on dev with beta.867 (5a890f661):
- #1 "After the last failed try the SAT Settings tab": case M1 green. It is the same text (h_set.load_failed) as on the Settings page, present in all five languages; the SAT tab itself was tested in English only.
- #2 "The user can ask again from the SAT page itself": cases M1 and M3 green.
- #3 "Values that were already shown and unsaved edits stay": case M2 green.
- #4 "A page test is red on the old page": M1, M2 and M3 of tests/webui/settings-load-failed-3822.test.mjs are red on the page of RC3 (3ede088df) and green on beta.867.

Evidence: OTGW-field-data/_builds/artifacts-b2b/tests-867/new-3822-2.log, old-3822.log, shot-3822-sat.png

Not verified: a real gateway, Firefox, Safari.

2026-12-25: public in 2.0.0-beta.883 (release commit 8b68c09f1, published 11:25). Change: 5a890f661, made as 2.0.0-beta.867.

2026-12-25, otgw-ux-designer: checked on a real gateway (.63, 2.0.0-beta.883+240132f) in Chrome and Firefox, with the settings request blocked in the browser, on the SAT Settings tab in Dutch and Italian. Message, Try again on the SAT page and kept edits (Dutch) are right. Not checked: German and Greek on this tab, Safari.

Source: OTGW-field-data/_comms/ux/review_3795_3819_3822_3823_real_883_2026-12-25.md, evidence in _comms/ux/real-883-2026-12-25/. This is not a field signal for the Done rule.
<!-- SECTION:NOTES:END -->
