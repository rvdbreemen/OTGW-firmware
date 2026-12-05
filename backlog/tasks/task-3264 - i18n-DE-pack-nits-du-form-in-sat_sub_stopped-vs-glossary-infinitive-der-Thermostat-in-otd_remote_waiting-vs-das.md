---
id: TASK-3264
title: >-
  i18n DE pack nits: du-form in sat_sub_stopped vs glossary infinitive, 'der
  Thermostat' in otd_remote_waiting vs 'das'
status: To Do
assignee: []
created_date: 2026-12-04 14:04
updated_date: '2026-12-05T08:11:00Z'
labels:
  - webui
  - i18n
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1245000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found in the TASK-3047 review. (1) de.json tools.sat_sub_stopped and tools.sat_sub_stopped_takeover use the du-imperative 'Prüfe'; glossary lines 210-214 prefer the infinitive ('Verbindung prüfen'), change both keys together. (2) de.json otd_remote_waiting says 'der Thermostat'; the rest of the pack says 'das Thermostat'. Web UI only, DE pack only, no urgency.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.
<!-- SECTION:NOTES:END -->
