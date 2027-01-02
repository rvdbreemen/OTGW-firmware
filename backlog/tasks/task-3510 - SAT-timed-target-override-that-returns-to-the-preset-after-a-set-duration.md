---
id: TASK-3510
title: 'SAT: timed target override that returns to the preset after a set duration'
status: To Do
assignee: []
created_date: '2026-12-17T16:15:00Z'
updated_date: '2027-01-02T20:50:35Z'
field_updated_at:
  content: '2027-01-02T20:50:35.809Z'
labels:
  - sat
  - feature
  - needs-maintainer-ok
milestone: 2.2.0
dependencies: []
priority: low
ordinal: 1415000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Lesson from VTherm 13.0.0-alpha1: a timed preset (force a preset for N minutes, then restore) and an optional 'manual override duration' that turns a manual target change into a timed override (feature_timed_preset_manager.py:36-37, 58, 76, 165-236). In our firmware a target set over MQTT (sat/target, sat/climate_target), REST or the web UI stays in force until the next change; no expiry was found (grep of SATtypes.h). Most useful for users who run SAT without Home Assistant. Product decision for Robert (needs-maintainer-ok): whether to add it, default duration, and how it interacts with presets, preset_sync, follow-thermostat, window handling and the frost guard. No change to how SAT controls the boiler, only to which target is active.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Robert's decision recorded verbatim with message id: add or not, default duration, scope (web UI, MQTT, REST, HA climate entity)
- [ ] #2 If added: arbitration with preset, preset_sync, follow_thermostat, window and frost guard specified in the plan and covered by host tests (expiry restores the right target in each case, reboot during an override)
- [ ] #3 If added: remaining override time visible in the web UI and published on MQTT/REST, with HA discovery for it
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Part of the feature-parity epic TASK-3514 (2026-12-17): this task closes a VTherm 13.0 / SAT 5.1.0 parity gap and counts toward re-scoring the comparison tables.

Robert, interactive in the session of pull request 759, 2027-01-02 21:35:27: "Taak 3510 in 2.2.0". The milestone goes from 2.1.0 to 2.2.0. It was asked as: take it into TASK-2001 (2.2.0) or keep it apart on 2.1.0; the advice was to take it in, because the checkbox and the slider of Sergeant D (register entries 730 and 732) are the same behaviour. Still open in criterion 1: the scope (web UI, MQTT, REST, Home Assistant). needs-maintainer-ok stays for that.

Robert, same session, 21:45:32: "Zet alles in 2.2.0", about all tasks around the weekly schedule. This task was already on 2.2.0.
<!-- SECTION:NOTES:END -->
