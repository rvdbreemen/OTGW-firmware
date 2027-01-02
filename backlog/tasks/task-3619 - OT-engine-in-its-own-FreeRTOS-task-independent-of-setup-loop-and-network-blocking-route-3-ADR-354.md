---
id: TASK-3619
title: >-
  OT engine in its own FreeRTOS task, independent of setup(), loop() and network
  blocking (route 3, ADR-354)
status: To Do
assignee: []
created_date: '2026-12-20T18:48:00Z'
updated_date: '2027-01-01T08:51:45Z'
field_updated_at:
  content: '2027-01-01T08:51:45.801Z'
labels:
  - opentherm
  - architecture
  - reliability
milestone: 2.1.0
dependencies:
  - TASK-3920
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

2026-12-31 20:56 Q45=A (Robert): depends on TASK-3920 (measure first). Milestone 2.1.0 kept but this task is probably not in the first 2.1.0 beta (TASK-3920 goes first).

2027-01-01 09:51 Claude-architect: dependency on TASK-3920 checked, it stays. Robert dropped phase 2 of TASK-3920 (Q51, "nee gaan we niet doen", Discord DM 1588478950055616704 of 2027-01-01 09:48 local): no boiler or thermostat simulator, no relay time. Phase 1, the cause of the late messages, goes on and still decides whether this task is built. The condition is the one of Q45: the main loop is the cause and gaps above 1.15 s remain after the smaller fix, now tested without a boiler. A shorter relay time is no proven reason for this task and cannot be one of its acceptance criteria. ADR-354 stays Proposed.
<!-- SECTION:NOTES:END -->
