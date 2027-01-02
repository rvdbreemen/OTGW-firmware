---
id: TASK-3510
title: 'SAT: timed target override that returns to the preset after a set duration'
status: To Do
assignee: []
created_date: '2026-12-17T16:15:00Z'
updated_date: '2027-01-02T20:37:54Z'
field_updated_at:
  content: '2027-01-02T20:37:54.354Z'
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

2027-01-02 21:35 local, Robert in the session (interactive): 'Taak 3510 in 2.2.0'. Milestone 2.1.0 -> 2.2.0, with the weekly schedule (TASK-2001). Sergeant D's model of 2027-01-02 (register entries 730 and 732: checkbox 'Keep manual override until next schedule change', else a 'Manual override period' of 15 minutes to 12 hours) is this timed behaviour; design PR #759 section 4.2. Still open for AC1: default duration and scope (web UI, MQTT, REST, HA), and what the period does with the schedule off. The label needs-maintainer-ok stays until those are answered.
<!-- SECTION:NOTES:END -->
