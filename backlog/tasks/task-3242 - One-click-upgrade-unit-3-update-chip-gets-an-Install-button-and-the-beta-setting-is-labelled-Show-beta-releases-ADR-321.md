---
id: TASK-3242
title: >-
  One-click upgrade unit 3: update chip gets an Install button and the beta
  setting is labelled 'Show beta releases' (ADR-321)
status: To Do
assignee: []
created_date: '2026-12-03T23:08:51Z'
updated_date: '2026-12-03T23:20:43Z'
labels: []
milestone: 2.0.0
dependencies:
  - TASK-3241
priority: medium
ordinal: 1240000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-321 and ADR-262. v2.js chip (v2.js:9275-9296) gets an Install action that opens /update with the chosen release; updatecheckbeta label becomes 'Show beta releases'; language per Robert's i18n answer.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Web UI test: with a newer stable the chip shows Install; with beta off no beta is offered; with a beta running betas are offered
- [ ] #2 The 'Show beta releases' label reuses updatecheckbeta and stays translatable in the settings UI (ADR-219); /update itself stays English
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Owner per coordinator 00:19: otgw-ux-designer. ADR-321 Accepted.
<!-- SECTION:NOTES:END -->
