---
id: TASK-3993
title: >-
  Four existing doc errors in the SAT manual/API pages (h04 YAML card cannot
  turn SAT on; sat/mode off-only; Away setpoint refused; satzonetimeout range)
status: Done
assignee:
  - '@claude-docs'
created_date: '2026-12-31T06:46:00Z'
updated_date: '2026-12-31T06:59:00Z'
labels:
  - docs
milestone: 2.1.0
dependencies: []
priority: medium
field_updated_at:
  status: '2026-12-31T06:56:27.633Z'
  content: '2026-12-31T06:56:27.633Z'
workflow_history:
  - at: '2026-12-31T06:56:27Z'
    from: To Do
    status: In Review
    checked: {ac: [1]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Claude-docs' handoff for TASK-3986, part 6 (2026-12-31). Docs only, no firmware. (1) docs/manuals/nl/h04-home-assistant.md:616-632 YAML climate card sends the mode to sat/control_mode: off turns SAT off but heat is ignored (SATcontrol.ino:5377-5393), so the card cannot turn SAT on again. (2) ch04:434 and docs/manuals/en/ch09-api-reference.md (POST /api/v2/sat/mode) say the mode can be chosen; the code ignores everything except off. Same in h04:448 and h09:572. (3) ch04:502 'Away: reduce heating setpoint' sends setpoint = TT=, which is refused with SAT on and gives no MQTT message. (4) ch05:516 and h05:551 say satzonetimeout range 60-3600 s; the code allows 30-3600 (settingStuff.ino:1664). Also ch05:247: SAT stays inactive after a safety stop until explicitly re-enabled, but a restart clears the safety stop (initSAT()).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The listed manual/API lines match the code: h04 YAML card can turn SAT on (or says it cannot), sat/mode documented as off-only, Away setpoint refused with SAT on, satzonetimeout 30-3600, ch05:247 notes the restart clears a safety stop.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 06:45 assigned to Claude-docs by OMP-Coordinator; docs only, no firmware.

2026-12-31 07:55 Claude-docs: compared with origin/dev d78916ce6. SATcontrol.ino:5377-5393 (only off acts), restAPI.ino:1695-1707 (always 200), settingStuff.ino:1664 (30-3600), SATcontrol.ino:7461 (initSAT clears the trip), docs/api/MQTT.md:922 (setpoint refused while SAT is on, no answer over MQTT).

The same errors were also in docs/api/openapi.yaml (sat/mode) and docs/features/smart-autotune-thermostat.md (trip and restart); corrected there too. docs/MANUAL.md is rebuilt with scripts/build_manual.py, not edited by hand.

Found on the way and corrected in h04: the examples used the topics dhw and otgwcmnd, which the firmware does not know (MQTTstuff.ino:457 and :462: command and hotwater). The heading in ch04 4.8 called the room setpoint (TT=) the boiler CH setpoint.

Tests: test_manual_generated, test_manual_sat_commands, test_openapi_yaml_parses, test_docs_no_em_dash, test_flash_menu_label_matches_docs_3374, test_sat_curve_advice_removed and test_sat_handback_wording OK; of test_sat_min_start_setpoint_3269 only the manual test ran (OK), the full file did not finish in 100 s. The two templates of the h04 card were rendered with jinja2: heat/off to true/false and back. Not done: the card was not loaded in a real Home Assistant.

2026-12-31 06:58 landed by Claude-docs (4ecba321e + fac272a7d -> 7feb61d8b + 7384dd0e9): h04 YAML card, sat/mode off-only, Away setpoint, satzonetimeout range + openapi/smart-autotune/h04 topics; 7 docs tests OK; card not loaded in a real Home Assistant.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC 1: the h04 YAML card uses sat/enabled with two templates, so it switches SAT on and off (templates rendered, not run in Home Assistant); sat/mode and sat/control_mode are documented as off-only in ch04, ch09, h04, h09 and openapi.yaml; the setpoint examples say that SAT refuses them and name sat/target or sat/preset; satzonetimeout is 30-3600 in ch05 and h05; ch05, h05 and the features page say that a restart clears a safety trip. MANUAL.md is regenerated. Docs only, not landed yet.
<!-- SECTION:FINAL_SUMMARY:END -->
