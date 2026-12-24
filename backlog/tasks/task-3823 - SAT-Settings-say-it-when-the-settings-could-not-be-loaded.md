---
id: TASK-3823
title: 'SAT Settings: say it when the settings could not be loaded'
status: To Do
assignee:
  - '@otgw-webui'
created_date: '2026-12-24T13:26:50Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The SAT Settings tab shows the same data as the Settings page: one request, up to 5 tries. When all tries fail, the tab stays empty or keeps the old values, without a message. TASK-3822 repairs this for the Settings page only. On the SAT page a user can only ask again by opening the Settings page or reloading the page: opening the SAT page does not ask for the settings again (v2.js, showPage). Read in the code at eab86695c, not tested; nobody has reported it. Robert, interactive in the coordinator session, read back 14:24 on 2026-12-24: "Ja, in 2.0.0".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After the last failed try the SAT Settings tab shows the same message as the Settings page, in all languages of the page.
- [ ] #2 The user can ask again from the SAT page itself, without going to the Settings page.
- [ ] #3 Values that were already shown and unsaved edits stay.
- [ ] #4 A page test is red on the old page and green on the new one.
<!-- AC:END -->
