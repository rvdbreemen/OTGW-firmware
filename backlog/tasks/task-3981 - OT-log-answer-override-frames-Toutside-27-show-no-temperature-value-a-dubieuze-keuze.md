---
id: TASK-3981
title: >-
  OT log + UI: show override values in answer-override frames (with '*' marker)
  and in the UI
status: To Do
assignee: []
created_date: '2026-12-30 19:54'
updated_date: '2026-12-30T20:03:00Z'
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

2026-12-30 20:00 Robert addition: because with an override no valid value from the boiler can come back, the value that comes from the boiler for that OT id may be ignored (e.g. Toutside: boiler returns Unknown-Data-Id/0/stale). Show/use the override value as override (log '*' + value; UI override indicator); ignoring the boiler value must not overwrite the canonical/measurement view. Applies to all PIC override OT ids.

2026-12-30 20:01 Robert: schedule after the 2.0.2 release as the next priority (not during the soak; dev freeze stays).

2026-12-30 20:03 Claude-webui findings (from code and PIC 6.8 sources, not on a device; file _comms/ux/task3976-overrides-2026-12-30/LOG-MARK-webui.md): (1) do not put '*' on every Answer line: if the PIC changed the question, the thermostat gets its own old value in the A line; '*' goes on the line with the value the gateway filled in (R when the question was changed; A for answers the PIC makes itself: 9, 20, 27, 28, 99, 100, SR=). (2) If the boiler does not know MsgID 27 there is no B line: the override is not recognized and also missing in /api/v2/otgw/overrides - confirm with a capture. (3) Only f8.8 values are stored; IDs 0, 20, 71, 99, 100 never in that list. (4) Change only the log text and marker: is_value_valid_for_master_topic() also decides what goes to MQTT; do not touch MQTT/SAT until Robert answers. Q18 advice: 2.0.3 (2.0.2 would need a new build/soak and points 1-2 need a capture first); ADR-103/118 are affected.
<!-- SECTION:NOTES:END -->
