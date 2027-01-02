---
id: TASK-4056
title: >-
  DHW water total starts again at zero when the filesystem mounts late in the
  boot
status: To Do
assignee:
  - '@claude-dev-22'
created_date: '2027-01-02 00:09'
updated_date: '2027-01-02T02:16:00Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
loadDHWWaterMeter() skips the load when LittleFS is not mounted. When a later step of the same boot mounts it, the next save writes /dhw_water.json from RAM and the old total is lost. Found by reading the code in the review of TASK-4019; a late mount was never seen on a real unit. Scope narrowed (OMP-Coordinator 2027-01-02 02:05): the water total only (dhwWaterMeter.ino + MQTT.md + CHANGELOG + new test). The SAT part is investigation and risk only in the notes (trace _evidence/task-4056/sat-trace.md). Owner @claude-dev-22; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 02:05 scope narrowed to the water total (dhwWaterMeter.ino + MQTT.md + CHANGELOG + new test); SAT part = investigation + risk in notes only (trace _evidence/task-4056/sat-trace.md).

2027-01-02 02:15 numbers update: 6/9 red, 9/9 green, 9/9 mutants; the exists() part removed from the scope (moved to TASK-4064).
<!-- SECTION:NOTES:END -->
