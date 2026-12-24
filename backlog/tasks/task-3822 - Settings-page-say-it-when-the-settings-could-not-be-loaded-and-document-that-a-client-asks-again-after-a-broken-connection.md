---
id: TASK-3822
title: >-
  Settings page: say it when the settings could not be loaded, and document that
  a client asks again after a broken connection
status: In Progress
assignee:
  - '@otgw-webui'
created_date: '2026-12-24T12:56:46Z'
updated_date: '2026-12-24T22:16:12Z'
field_updated_at:
  status: '2026-12-24T22:16:12.510Z'
  content: '2026-12-24T22:16:12.510Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The settings page asks for the settings up to 5 times, with waits of 0.4, 0.8, 1.6 and 3.2 seconds (v2.js:5653-5658 and v2.js:114-135 at 55ce1c423). When all 5 tries fail it shows nothing: the page keeps the old values, or stays empty at the first load (v2.js:5689, an empty catch). A user cannot see the difference between "no settings" and "not loaded". Since beta.808 the gateway also closes a connection on purpose when a value changes while the answer is sent; docs/api/README.md does not say that a client has to ask again then. Both are small. Nobody has reported the empty page.

Evidence: code read by otgw-dev-2 at 55ce1c423; the broken-off answers were measured on .63 and .76, ledger 2.0.0-beta.813+55ce1c4.

Robert, interactive in the coordinator session, 13:50 on 2026-12-24: "Ja, in 2.0.0".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After the last failed try the settings page shows a message that the settings could not be loaded, in all languages of the page; opening Settings again asks again.
- [ ] #2 Values that were already shown and edits that were not saved yet stay on the page.
- [ ] #3 docs/api/README.md says that the gateway can close a connection before the answer is complete (value changed during the answer, or low memory) and that the client must ask again.
- [ ] #4 A page test is red on the old page and green on the new one.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24, otgw-webui, beta.867: the Settings page shows "The settings could not be loaded." with Try again after the last failed try. settings-load-failed-3822.test.mjs 12 of 12 on the new page, 9 of 12 red on the page of RC3. Results: OTGW-field-data/_builds/artifacts-b2b/tests-867/result.txt.
<!-- SECTION:NOTES:END -->
