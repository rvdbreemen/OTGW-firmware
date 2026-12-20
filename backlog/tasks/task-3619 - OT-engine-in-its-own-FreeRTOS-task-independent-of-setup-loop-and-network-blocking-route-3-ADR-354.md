---
id: TASK-3619
title: >-
  OT engine in its own FreeRTOS task, independent of setup(), loop() and network
  blocking (route 3, ADR-354)
status: To Do
assignee: []
created_date: '2026-12-20T18:48:00Z'
updated_date: '2026-12-20T20:20:00Z'
labels:
  - opentherm
  - architecture
  - reliability
milestone: 2.1.0
dependencies:
  - TASK-3522
priority: medium
ordinal: 3612000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 2026-12-20 (cloud session, interactive, 18:48 UTC): "En route 38: dan voor 2.1.0." (read as route 3 of the boot analysis: the OT-Direct engine in its own high-priority task, ADR-354, which is Proposed and waits for the TASK-3522 histogram). Makes the engine independent of setup(), loop() and any blocking call. Needs the shared state (command ring, boiler caches, state.otd, REST/MQTT writes) made thread-safe and a broad regression run.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Part of epic TASK-3622 (bench handover, 2026-12-20): its plan gives the bench order and the builds to use for this task.
<!-- SECTION:NOTES:END -->
