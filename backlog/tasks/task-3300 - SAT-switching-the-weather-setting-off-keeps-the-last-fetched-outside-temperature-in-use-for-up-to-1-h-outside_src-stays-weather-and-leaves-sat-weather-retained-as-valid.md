---
id: TASK-3300
title: >-
  SAT: switching the weather setting off keeps the last fetched outside
  temperature in use for up to 1 h (outside_src stays weather) and leaves
  sat/weather retained as valid
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-07T04:46:28Z'
updated_date: '2026-12-22T12:00:43Z'
labels:
  - sat
  - weather
  - needs-decision
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1272000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found on .76 by the bench-tester (loopback OT-Direct): satweatherenable true gave sat/status outside_src=weather outside_temp=5; after satweatherenable false the status kept outside_src=weather and outside_temp=5 with a growing age, and sat/weather stayed valid=true. Findings (otgw-dev, code read 2026-12-07): state.sat.weather.bValid is set only at SATweather.ino:531 and never cleared; satResolveOutsideTemp() SATcontrol.ino:2977 accepts the weather value while bValid and younger than 1 h (SAT_OUTSIDE_VALID_MS) and does NOT read settings.sat.bWeatherEnable; no fetch happens when disabled (SATweather.ino:479); weatherPublishMQTT() returns early when disabled (SATweather.ino:736) so the retained sat/weather keeps its last payload. After 1 h the value expires by itself and the next source or none (entries 56/57 hand-back) applies. Register: entries 57 and 126 (valid 1 h whatever its source), 139; no entry says what happens to the cached weather value when the user turns weather off (grep of a register copy at 80e9571, the live register is being checked by otgw-docs). Options for Sergeant D (question Q-WXOFF1 via BlueFlame): A keep, document the 1 h expiry; B drop the weather value when the setting is switched off (SAT then uses the next source or hands back; behaviour change); C only republish sat/weather as valid=false on disable (fixes the stale retained topic, SAT input unchanged). Recommendation C+A. THE BEHAVIOUR WAITS FOR HIS ANSWER; this task holds the findings and the options only. No code before his answer.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Sergeant D's answer to Q-WXOFF1 is recorded in the register before any change: recorded as register entry 651 (option C)
- [ ] #2 Option C of entry 651 implemented (control stays as today; a new "not valid" mark is published for the weather values when the weather option is turned off) with a host test red on the old code, green on the fix, on the real satResolveOutsideTemp / weather publish path
- [ ] #3 Docs state what happens to the outside temperature when weather is switched off
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
ACs: 2026-12-12 otgw-docs, on the coordinator's order: AC1 and AC2 updated, Q-WXOFF1 is answered as register entry 651 (option C). No AC ticked, AC3 unchanged.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
