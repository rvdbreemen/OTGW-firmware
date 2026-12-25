---
id: TASK-3822
title: >-
  Settings page: say it when the settings could not be loaded, and document that
  a client asks again after a broken connection
status: In Review
assignee:
  - '@otgw-webui'
created_date: '2026-12-24T12:56:46Z'
updated_date: '2026-12-25T13:42:50Z'
field_updated_at:
  status: '2026-12-25T08:52:59.242Z'
  content: '2026-12-25T13:42:50.092Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 3778000
workflow_history:
  - at: '2026-12-24T12:56:46Z'
    status: To Do
  - at: '2026-12-24T22:16:12Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T08:52:59Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The settings page asks for the settings up to 5 times, with waits of 0.4, 0.8, 1.6 and 3.2 seconds (v2.js:5653-5658 and v2.js:114-135 at 55ce1c423). When all 5 tries fail it shows nothing: the page keeps the old values, or stays empty at the first load (v2.js:5689, an empty catch). A user cannot see the difference between "no settings" and "not loaded". Since beta.808 the gateway also closes a connection on purpose when a value changes while the answer is sent; docs/api/README.md does not say that a client has to ask again then. Both are small. Nobody has reported the empty page.

Evidence: code read by otgw-dev-2 at 55ce1c423; the broken-off answers were measured on .63 and .76, ledger 2.0.0-beta.813+55ce1c4.

Robert, interactive in the coordinator session, 13:50 on 2026-12-24: "Ja, in 2.0.0".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 After the last failed try the settings page shows a message that the settings could not be loaded, in all languages of the page; opening Settings again asks again.
- [x] #2 Values that were already shown and edits that were not saved yet stay on the page.
- [x] #3 docs/api/README.md says that the gateway can close a connection before the answer is complete (value changed during the answer, or low memory) and that the client must ask again.
- [x] #4 A page test is red on the old page and green on the new one.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24, otgw-webui, beta.867: the Settings page shows "The settings could not be loaded." with Try again after the last failed try. settings-load-failed-3822.test.mjs 12 of 12 on the new page, 9 of 12 red on the page of RC3. Results: OTGW-field-data/_builds/artifacts-b2b/tests-867/result.txt.

2026-12-25 otgw-docs, evidence from otgw-webui, on dev with beta.867 (5a890f661):
- #1 "After the last failed try the settings page shows a message": cases L1 and L3 green, L1 also in Dutch, German and Greek. For Italian the test checks only that the pack has its own text, not the screen. "opening Settings again asks again" is in L1 and L4.
- #2 "Values that were already shown and edits": cases L2 and L5 green.
- #3 "docs/api/README.md says that the gateway can close": text on dev since 6af51f1ec (beta.808): "Treat a reset like a `503` and retry after a short pause. An answer sent in pieces can also be broken off after a `200`, when a setting changes while it is sent: treat it as failed and ask again."
- #4 "A page test is red on the old page": tests/webui/settings-load-failed-3822.test.mjs, 12 of 12 on beta.867; on the page of RC3 (3ede088df) 9 of 12 red. L4, L5 and the Italian text check are green there too.

Evidence: OTGW-field-data/_builds/artifacts-b2b/tests-867/new-3822-2.log, old-3822.log, shot-3822-empty.png, shot-3822-edit.png

Not verified: a real gateway, Firefox, Safari. The page tests run in Chrome with a fake gateway.

2026-12-25: public in 2.0.0-beta.883 (release commit 8b68c09f1, published 11:25). Change: 5a890f661, made as 2.0.0-beta.867.

2026-12-25, otgw-ux-designer: checked on a real gateway (.63, 2.0.0-beta.883+240132f) in Chrome 159 and Firefox 153, with the settings request blocked in the browser. Message, Try again and kept edits are right, in English and Dutch. Not checked: Safari, a phone, a gateway that is really too busy.

Source: OTGW-field-data/_comms/ux/review_3795_3819_3822_3823_real_883_2026-12-25.md, evidence in _comms/ux/real-883-2026-12-25/. This is not a field signal for the Done rule.
<!-- SECTION:NOTES:END -->
