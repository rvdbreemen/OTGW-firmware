---
id: TASK-3197
title: >-
  Settings writes from MQTT, SAT and OT-Direct are dropped silently while a
  settings.ini upload waits for a reboot
status: To Do
assignee: []
created_date: '2026-12-02T13:22:00Z'
updated_date: '2026-12-05T08:10:00Z'
labels:
  - process
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1223000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3195 (architect nit). While settingsRebootPending(), writeSettings() returns true without writing; postSettings answers 409 and device/info shows settings_reboot_pending, but changes made through MQTT commands, SAT and OT-Direct code paths (direct writeSettings callers) are lost without a visible answer. Decide per source: log, refuse, or accept (UI banner on settings_reboot_pending). The flash tool flow is unaffected (reboots at once).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Per writer (MQTT set command, SAT, OT-Direct) the behaviour while pending is decided and recorded; a refusal or visible message where the user can see it
- [ ] #2 evaluate.py --quick no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.
<!-- SECTION:NOTES:END -->
