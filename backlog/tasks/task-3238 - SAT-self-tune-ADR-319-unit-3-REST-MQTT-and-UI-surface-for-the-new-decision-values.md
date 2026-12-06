---
id: TASK-3238
title: >-
  SAT self-tune ADR-319 unit 3: REST, MQTT and UI surface for the new decision
  values
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-03T22:23:06Z'
updated_date: '2026-12-06T22:35:00Z'
labels:
  - sat
  - self-tune
  - adr-319
milestone: 2.0.0
dependencies:
  - TASK-3237
ordinal: 1236000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-319 unit 3 of 4, milestone 2.0.0. Decide and implement which of the new decision values (E, the per-part medians, the step, the reason) are exposed next to the existing self-tune values, through the existing flat MQTT topics (ADR-101) and REST fields. No new setting (ADR-319). If nothing beyond the log line is needed, close with that finding and the reason.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The existing self-tune REST and MQTT fields are listed with file:line, and per new value: exposed or not, with the reason
- [ ] #2 Any new field has a host or web UI test; the reasons few_parts, parts_disagree and no_clock_legacy appear wherever reasons are shown today
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-06 23:3x otgw-poc-dev, inventory on origin/dev (read this session). Existing self-tune fields: REST /api/v2/sat curve_tune {running, window_hours, window_hours_needed, last_decision, last_reason, advice_7d{state,days_with_data,coeff}, excluded_hours{<reason>}} SATcontrol.ino:5006-5023; MQTT flat topics sat/curve_tune/{running,window_hours,last_decision,last_reason,advice_7d/*,excluded_hours/<reason>} SATcontrol.ino:5589-5612 (ADR-101, on change); UI satRenderTune data/v2.js:7758 with reason texts tools.sat_tune_r_<code> (v2.js:1906-1928, i18n/{nl,de,el}.json, test tests/webui/sat-tune-progress.test.mjs:107). New decision values: the reason is already carried (lastReason, 16 byte buffer, SATcontrol.ino:7548; longest new code no_clock_legacy = 15 fits). E, per-part medians, hours, parts, step: only in the SATTUNEP log line (ADR-320 P14); the step shows as the coefficient change. Proposed (KISS, ADR-319: no new setting): no new REST or MQTT field for E/medians/step. GAP found: the UI has no text for few_parts, parts_disagree, pending, no_clock_legacy (reasons set at SATcontrol.ino:7007, 7019, 7023, 7062), they show as raw codes. Fix = four texts in v2.js + nl/de/el + test (next).
<!-- SECTION:NOTES:END -->
