---
id: TASK-3910
title: >-
  Web UI: the frost protection message on the SAT page gets space above it and
  only its first sentence bold
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-27T09:09:39Z'
updated_date: '2026-12-30T23:48:44Z'
field_updated_at:
  status: '2026-12-27T09:09:57.551Z'
  assignee: '2026-12-30T23:48:41.615Z'
  content: '2026-12-30T23:48:44.299Z'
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
  - at: '2026-12-27T09:55:32Z'
    checked: {ac: [1]}
  - at: '2026-12-27T09:55:33Z'
    checked: {ac: [2]}
  - at: '2026-12-27T09:55:35Z'
    checked: {ac: [3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Two layout points of otgw-ux-designer on the message that says that frost protection is on (TASK-3772): about 8 px of space above the message, and only the first sentence bold. The text itself does not change.

Robert, interactive in the coordinator session, 2026-12-27, 10:04, to the question whether this still goes into RC5: "Ja, in RC5". The recommended option was 2.0.1; the option that he chose said that it can go along because the full test run has not started. By otgw-dev-2, as beta.1027.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The message has about 8 px of space above it on the SAT page
- [x] #2 Only the first sentence of the message is bold, in every state of the message and in every language of the web page; the text is unchanged
- [x] #3 Screenshots before and after, on a wide screen and on a phone width, in the light and the dark theme, with synthetic data
- [ ] #4 The affected web tests pass and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
beta.1027 (1949b3744, lane, not on dev yet): one CSS rule for the frost message on the SAT page, 8 px above it and normal weight for the rest of the text. Evidence: OTGW-field-data/_evidence/task-3910 (rg.out, rest.out, shots-old, shots-new, wide.png, phone.png).

Read back by otgw-docs, 2026-12-27, 10:56. #1 and #2: the browser test measures 8 to 12 px and one bold sentence in both states of the message, in en, nl, de, el and it; 8 of 8 fail on the old style, each half of the rule alone fails too, and the whole file is 25 of 25 green on the new one. The quiet line without a room temperature has no bold and did not change. #3: the screenshots show it on both widths and in both themes. #4 stays open: the other web tests that name v2.css run in the full test run of RC5. Not seen on a unit.

2026-12-31 00:42 AC handover (Claude-dev-2 -> coordinator): AC4 -> Claude-webui.

2026-12-31 00:46 Claude-webui took over AC4 from Claude-dev-2 (hand-over in 1fb8374d5, assigned by OMP-Coordinator). The 36 web tests that name v2.css run in one round together with TASK-3976, which changes v2.css too; the evidence names both tasks.
<!-- SECTION:NOTES:END -->
