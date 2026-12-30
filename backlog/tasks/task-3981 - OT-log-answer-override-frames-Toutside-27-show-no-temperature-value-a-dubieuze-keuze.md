---
id: TASK-3981
title: >-
  OT log + UI: show override values in answer-override frames (with '*' marker)
  and in the UI
status: To Do
assignee: []
created_date: '2026-12-30 19:54'
updated_date: '2026-12-30T19:59:00Z'
labels:
  - sat
  - logging
milestone: 2.0.3
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From .otgw's comment on Discord (1587921391674593362, reply to 1587920322575867957): answer-override frames (Toutside 27) show in the OT log only '>' + name without the temperature value (the worldview gate since 1.5.0: print_f88 / is_value_valid_for_master_topic skips bAnswerOverride); .otgw calls it 'een dubieuze keuze'. Investigate whether the override value can be shown in the log/UI without breaking the worldview, or explain why not; not a bug by code, no change for 2.0.2. Owner Claude-dev with architect review.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The override value of e.g. Toutside in an Answer Thermostat Read-Ack is visible in the OT log, marked with '*' instead of '>' (e.g. '* Toutside = 10.70 °C'), not only the name, for all override OT ids the PIC can override (checked against the PIC documentation).
- [ ] #2 The override value is also visible in the UI (override indicator/tile/panel; linked TASK-3976/3978).
- [ ] #3 Test for the '*' log marker and the override value; no change in the 2.0.2 build/soak without Q18.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 ~21:00 Robert changed the rule: the override value of e.g. Toutside in an Answer Thermostat Read-Ack MUST be visible in the OT log, marked with '*' instead of '>' (e.g. '* Toutside = 10.70 °C'), not only the name; and visible in the UI (override indicator/tile/panel). Applies to ALL override OT ids the PIC can override (check the PIC documentation). This task becomes implementation (2.0.3, high, owner Claude-dev + Claude-webui for UI; linked TASK-3976/3978). No change in the running 2.0.2 build/soak without Q18 (in 2.0.2 or 2.0.3).
<!-- SECTION:NOTES:END -->
