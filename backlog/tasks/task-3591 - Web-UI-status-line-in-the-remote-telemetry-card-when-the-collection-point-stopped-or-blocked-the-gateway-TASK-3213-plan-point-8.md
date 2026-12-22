---
id: TASK-3591
title: >-
  Web UI: status line in the remote telemetry card when the collection point
  stopped or blocked the gateway (TASK-3213 plan point 8)
status: To Do
assignee: []
created_date: '2026-12-19T14:53:58Z'
updated_date: '2026-12-22T12:07:49Z'
labels:
  - webui
  - telemetry
milestone: 2.1.0
dependencies:
  - TASK-3213
priority: medium
ordinal: 3589000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert answered A (DM 1578448012194095167, relayed by the coordinator 2026-12-04, option A of the TASK-3213 AC1 question): one plain, neutral status line in the Remote telemetry card when /api/v2/health remote_telemetry.blocked or .stopped is true (blocked wins when both). Suggested wording, to be reviewed: stopped: Paused by the collection point. Nothing is sent until it resumes; checking again every {poll_minutes} min. blocked: Blocked by the collection point. Nothing is sent; checking again every {poll_minutes} min. No change to the consent text or consent_ver (ADR-302). Source: TASK-3213 plan point 8. Depends on TASK-3213 (otgw-dev-2) shipping the health fields stopped, blocked and poll_minutes: none of them is on origin/dev yet (only ring_refused is); do not start before they are. The no-PSRAM board keeps the card hidden (TASK-3369).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 en, nl, de and el language keys for both lines, and their help text where the card has one, in the same commit as the UI change (t() helper, ADR-219 and ADR-220); the i18n key parity test passes
- [ ] #2 UI test on the real v2.js, red first then green: the state line is rendered for stopped, for blocked, for both (blocked wins) and for neither (no line), with poll_minutes filled in; no consent text or consent_ver change
- [ ] #3 One screenshot of the card with the line for stopped and one for blocked, taken with synthetic data only (no real gateway id, place or address)
- [ ] #4 docs/guides/remote-telemetry.md describes the status line and the poll interval
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
