---
id: TASK-3993
title: >-
  Four existing doc errors in the SAT manual/API pages (h04 YAML card cannot
  turn SAT on; sat/mode off-only; Away setpoint refused; satzonetimeout range)
status: To Do
assignee:
  - '@claude-docs'
created_date: '2026-12-31 06:46'
updated_date: '2026-12-31T06:46:00Z'
labels:
  - docs
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Claude-docs' handoff for TASK-3986, part 6 (2026-12-31). Docs only, no firmware. (1) docs/manuals/nl/h04-home-assistant.md:616-632 YAML climate card sends the mode to sat/control_mode: off turns SAT off but heat is ignored (SATcontrol.ino:5377-5393), so the card cannot turn SAT on again. (2) ch04:434 and docs/manuals/en/ch09-api-reference.md (POST /api/v2/sat/mode) say the mode can be chosen; the code ignores everything except off. Same in h04:448 and h09:572. (3) ch04:502 'Away: reduce heating setpoint' sends setpoint = TT=, which is refused with SAT on and gives no MQTT message. (4) ch05:516 and h05:551 say satzonetimeout range 60-3600 s; the code allows 30-3600 (settingStuff.ino:1664). Also ch05:247: SAT stays inactive after a safety stop until explicitly re-enabled, but a restart clears the safety stop (initSAT()).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The listed manual/API lines match the code: h04 YAML card can turn SAT on (or says it cannot), sat/mode documented as off-only, Away setpoint refused with SAT on, satzonetimeout 30-3600, ch05:247 notes the restart clears a safety stop.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 06:45 assigned to Claude-docs by OMP-Coordinator; docs only, no firmware.
<!-- SECTION:NOTES:END -->
