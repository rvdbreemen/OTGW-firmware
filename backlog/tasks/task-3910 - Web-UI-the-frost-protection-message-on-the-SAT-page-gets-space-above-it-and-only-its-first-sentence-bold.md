---
id: TASK-3910
title: >-
  Web UI: the frost protection message on the SAT page gets space above it and
  only its first sentence bold
status: In Progress
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-27T09:09:39Z'
updated_date: '2026-12-27T09:09:57Z'
field_updated_at:
  status: '2026-12-27T09:09:57.551Z'
  assignee: '2026-12-27T09:09:57.551Z'
labels:
  - webui
  - sat
milestone: 2.0.0
dependencies:
  - TASK-3772
priority: low
ordinal: 3866000
workflow_history:
  - at: '2026-12-27T09:09:50Z'
    status: To Do
  - at: '2026-12-27T09:09:57Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Two layout points of otgw-ux-designer on the message that says that frost protection is on (TASK-3772): about 8 px of space above the message, and only the first sentence bold. The text itself does not change.

Robert, interactive in the coordinator session, 2026-12-27, 10:04, to the question whether this still goes into RC5: "Ja, in RC5". The recommended option was 2.0.1; the option that he chose said that it can go along because the full test run has not started. By otgw-dev-2, as beta.1027.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The message has about 8 px of space above it on the SAT page
- [ ] #2 Only the first sentence of the message is bold, in every state of the message and in every language of the web page; the text is unchanged
- [ ] #3 Screenshots before and after, on a wide screen and on a phone width, in the light and the dark theme, with synthetic data
- [ ] #4 The affected web tests pass and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->
