---
id: TASK-3970
title: 'Setup wizard: the page behind it must not scroll'
status: To Do
assignee: []
created_date: '2026-12-30 15:18'
updated_date: '2026-12-30T15:18:00Z'
labels:
  - webui
  - ux
milestone: 2.1.0
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Proposal by Claude-ux-designer (2026-12-30): at 375x667 the setup wizard shows two scrollbars side by side (screenshot OTGW-field-data/_comms/ux/task3955-registration-2026-12-30/page/r-wizard-de-light-375x667-top.png). Suspected cause: #onbBack is position:fixed with its own overflow:auto and nothing locks the page behind it; read from origin/dev before TASK-3955, not measured. Effect: on screens with fixed scrollbars about 15 px less width, and the page behind can scroll along. Low priority, not for TASK-3955 and not blocking 2.0.2. Owner Claude-webui, reviewed by Claude-ux-designer.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 With the wizard open at 375x667 there is one scrollbar and the page behind does not scroll.
- [ ] #2 After closing the wizard the page is at the same scroll position as before.
- [ ] #3 A browser test is red on the old code and green on the new.
- [ ] #4 Check whether satOnbBack has the same problem and fix it too if so.
<!-- AC:END -->
