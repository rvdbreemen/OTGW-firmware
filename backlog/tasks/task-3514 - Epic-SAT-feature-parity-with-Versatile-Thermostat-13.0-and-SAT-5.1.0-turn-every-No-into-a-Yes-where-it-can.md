---
id: TASK-3514
title: >-
  Epic: SAT feature parity with Versatile Thermostat 13.0 and SAT 5.1.0 (turn
  every No into a Yes where it can)
status: To Do
assignee: []
created_date: '2026-12-17T18:40:00Z'
updated_date: '2026-12-17T18:49:00Z'
labels:
  - sat
  - feature-parity
  - epic
  - parked
  - needs-sergeant-d
milestone: 2.1.0
dependencies:
  - TASK-3507
  - TASK-3508
  - TASK-3509
  - TASK-3510
  - TASK-2002
priority: high
ordinal: 1419000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 2026-12-17 (interactive, 18:32 UTC): "van alle features waar mijn firmware versie van SAT nu NEE scoort ten opzichte van de andere twee, wil ik dat je een JA gaat scoren, als dat kan." and "Mijn doel is om vergelijkbaar of beter te worden dan Vtherm in elk geval". The OTGW-site comparison page (TASK-3511, PR 26) stays unpublished until this epic is done where it can be.

Scope: every row of the three-way comparison (VTherm 13.0 / SAT 5.1.0 / SAT in OTGW-firmware, report artifact and docs/sat/vtherm-comparison-2026-11-13.md addendum) where FW scores No or Partly and VT or S5 scores Yes, plus S5 modules FW lacks. Rows where FW already scores Yes (OpenTherm modulation, outdoor compensation, coefficient learning, window by sensor, heating-failure detection, low-load PWM, runs without HA) are out of scope except where a sub-task deepens them.

Existing tasks that belong to this epic: TASK-3510 (timed target override = VT timed presets), TASK-2002 (morning preheat = S5 preheat.py), TASK-3508 and TASK-3509 (self-tune convergence = VT auto-TPI completion), TASK-3507 (VTherm central boiler -> sat/valves_open coupling).

Not taken up: wind compensation (S5 measures wind but does not apply it: demand_control.py:308-330 has no wind term; FW already fetches wind in SATweather.ino:55-57), so there is no gap to close.

Done when every sub-task is Done or explicitly dropped by Robert with his words quoted, and the comparison tables (TASK-3511 page, report) are updated to the new scores.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every sub-task Done or dropped by Robert (quoted)
- [ ] #2 Three-way table and merit table re-scored with evidence; TASK-3511 page updated before it is published
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Parked (Robert, interactive, 18:47 UTC 2026-12-17): "Voor nu parkeer 3514, on hold. En ook als we hem gaan oppakken, dan bespreken we het eerst met SergeantD." Not picked up by /implement-next-task or auto-advance. When un-parked: discuss the epic with Sergeant D first, before any planning or code of a sub-task.
<!-- SECTION:NOTES:END -->
