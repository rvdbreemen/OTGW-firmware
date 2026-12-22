---
id: TASK-3238
title: >-
  SAT self-tune ADR-319 unit 3: REST, MQTT and UI surface for the new decision
  values
status: Done
assignee:
  - '@claude'
created_date: '2026-12-03T22:23:06Z'
updated_date: '2026-12-22T06:40:17Z'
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
- [x] #1 The existing self-tune REST and MQTT fields are listed with file:line, and per new value: exposed or not, with the reason
- [x] #2 Any new field has a host or web UI test; the reasons few_parts, parts_disagree and no_clock_legacy appear wherever reasons are shown today
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-06 23:3x otgw-poc-dev, inventory on origin/dev (read this session). Existing self-tune fields: REST /api/v2/sat curve_tune {running, window_hours, window_hours_needed, last_decision, last_reason, advice_7d{state,days_with_data,coeff}, excluded_hours{<reason>}} SATcontrol.ino:5006-5023; MQTT flat topics sat/curve_tune/{running,window_hours,last_decision,last_reason,advice_7d/*,excluded_hours/<reason>} SATcontrol.ino:5589-5612 (ADR-101, on change); UI satRenderTune data/v2.js:7758 with reason texts tools.sat_tune_r_<code> (v2.js:1906-1928, i18n/{nl,de,el}.json, test tests/webui/sat-tune-progress.test.mjs:107). New decision values: the reason is already carried (lastReason, 16 byte buffer, SATcontrol.ino:7548; longest new code no_clock_legacy = 15 fits). E, per-part medians, hours, parts, step: only in the SATTUNEP log line (ADR-320 P14); the step shows as the coefficient change. Proposed (KISS, ADR-319: no new setting): no new REST or MQTT field for E/medians/step. GAP found: the UI has no text for few_parts, parts_disagree, pending, no_clock_legacy (reasons set at SATcontrol.ino:7007, 7019, 7023, 7062), they show as raw codes. Fix = four texts in v2.js + nl/de/el + test (next).

2026-12-06 23:4x AC1+AC2 evidence: tests/webui/sat-tune-progress.test.mjs 'every reason the firmware sends has a text' now lists few_parts, parts_disagree, pending, no_clock_legacy: RED before (AssertionError few_parts has no English text), GREEN after (17 of 17 OK, node --test); tests/webui/i18n-lang.test.mjs 6 OK; test_sat_name_consistent 3 OK; test_sat_handback_wording 4 OK; JSON of nl/de/el parses. No new REST/MQTT field (decision above). NOT verified: the rendered text on a unit/in a browser (bench), the nl/de/el wording by a native reviewer (translation skill not run), python evaluate.py --quick and the full tests folder. Local commit on lane/poc-3238, not pushed, not built.

Follow-up for the native review of the nl/de/el texts: task create hung here (stale create lock after a killed call), so the follow-up task is not filed yet; coordinator asked to file it (title: Native review of the four self-tune reason texts in nl, de and el).

Checked for TASK-3483 AC10: the inventory in these notes names advice_7d as an existing field. TASK-3483 removed that field from REST and MQTT. The fields this task added for the self-tune do not depend on it, so the criteria stay met.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: existing self-tune REST (SATcontrol.ino:5006-5023) and MQTT (SATcontrol.ino:5589-5612) fields listed with file:line in the 2026-12-06 note; new values (E, per-part medians, hours, parts, step) are NOT exposed: only the SATTUNEP log line carries them, nothing reads them (KISS, ADR-319 no new setting); the reason is already carried by last_reason. AC2: gap found and fixed: few_parts, parts_disagree, pending, no_clock_legacy had no UI text (shown as raw codes); texts added in v2.js and i18n nl/de/el. tests/webui/sat-tune-progress.test.mjs red on old code (few_parts has no English text), green 17 of 17 after; i18n-lang 6 OK; test_sat_name_consistent 3 OK; test_sat_handback_wording 4 OK; evaluate --quick 0 failed. Pushed as 74ce2bad9 (beta.559). NOT verified: the text rendered in a browser or on a unit; wording of the nl, de and el texts by a native reviewer; full tests folder (NAS rule). Follow-up for the native review: see the task named in the notes.
<!-- SECTION:FINAL_SUMMARY:END -->
