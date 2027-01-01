---
id: TASK-4027
title: Telemetry consent dialog does not follow a language change
status: Done
assignee:
  - '@claude-webui'
created_date: '2027-01-01T09:37:00Z'
updated_date: '2027-01-01T13:49:00Z'
labels:
  - webui
milestone: 2.0.5
dependencies: []
priority: low
field_updated_at:
  status: '2027-01-01T13:44:59.485Z'
  content: '2027-01-01T13:44:59.485Z'
workflow_history:
  - at: '2027-01-01T13:44:59Z'
    from: To Do
    status: In Progress
    checked: {ac: [1]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 09:37 (found by OMP-ux-designer during the TASK-4024 review): the telemetry consent question does not follow a language change; not in TASK-4024 scope. Low, milestone 2.0.5 or later; owner candidate Claude-webui.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 After a language change an open telemetry consent question shows its buttons, guide link and registration line in the new language at once. Its title and the consent text stay English in every language until Robert approves a translation (ADR-302 decision 9, ADR-309). The change of language sends no answer and keeps the question open. A test is red on the old v2.js, and i18n-telemetry-consent-sync stays green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 09:38 OMP-Coordinator: check ADR-309 (telemetry consent always in English) before building: Claude-architect/Claude-webui confirm if it still applies or is superseded; on conflict first an ADR decision, no silent break.

2027-01-01 09:40 ADR-309 Accepted, not superseded (Claude-architect): no new ADR. AC1 updated: consent title/text stay English; buttons, guide link, registration line follow the language. A translated consent text needs Robert's approval per translation (TASK-3092 AC4 is the separate task).

2027-01-01 09:42 Claude-webui approach (agreed): data-i18n on buttons, guide link, registration line, location hint and chip; applyI18n() translates them in place, also in the Settings switch window; nothing rebuilt, question stays open, no answer sent; rtel.title and rtel.dlg_* untouched. Own lane from dev after 2.0.5 build; order: 4024 test/commit, then 4027. Task file will be pushed after the silence window.

2027-01-01 10:40 Claude-webui: code and focused tests ready (lane/claude-4027 ee091d4aa on 39c878372; beta.8 provisional; clean; not pushed). Two new tests + i18n-telemetry-consent-sync: 83/83 green, exactly the two red on old v2.js; question stays open, sends nothing, title and consent text stay English. Not run: other web tests/evaluate (bench window), real browser/gateway. After bench: 4024 first, then 4027.

2027-01-01 Claude-webui, lane/claude-4027 (on lane/claude-4024): the buttons, guide link, registration line, location hint and header chip carry data-i18n, so applyI18n() translates them in place, in the question in the header and in the dialog of the Settings switch. Title and consent text untouched (ADR-309).

Evidence: two new tests in tests/webui/remote-telemetry-optin.test.mjs; with i18n-telemetry-consent-sync 83/83 green, on the old v2.js exactly the two new ones red. They check that the question stays open, sends nothing and keeps the English title and consent text. Chrome: the five telemetry test files 35/35. Not verified: a language change with the question open in a real browser, a real gateway.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Landed on dev 9edf9bb55 (eab0ba2ae, 2.0.5-beta.9): buttons, guide link, registration line, location hint and chip of the telemetry question follow a language change at once; title and consent text stay English (ADR-302 decision 9, ADR-309). 2 new tests red on old; 5 telemetry files Chrome 35/35. Not verified: language switch with the question open in a real browser, gateway, build.
<!-- SECTION:FINAL_SUMMARY:END -->
