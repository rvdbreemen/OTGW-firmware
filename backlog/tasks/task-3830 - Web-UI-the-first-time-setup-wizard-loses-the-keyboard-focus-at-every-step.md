---
id: TASK-3830
title: 'Web UI: the first-time setup wizard loses the keyboard focus at every step'
status: To Do
assignee: []
created_date: '2026-12-24T18:36:32Z'
updated_date: '2026-12-24T18:36:38Z'
field_updated_at:
  content: '2026-12-24T18:36:38.729Z'
labels:
  - webui
  - accessibility
milestone: 2.0.1
dependencies:
  - TASK-3819
priority: low
ordinal: 3786000
workflow_history:
  - at: '2026-12-24T18:36:35Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive in the coordinator session, read back 19:20 on 2026-12-24, chose this task for 2.0.1: the places that TASK-3819 does not cover.

The setup wizard replaces the whole page at each step, and the keyboard focus falls back to the page body. Measured on 2026-12-24 by otgw-ux-designer with real key presses on a simulated gateway, on beta.835 and on 634dae971: after Begin, and after Continue on the location step. The other steps use the same render() (read in the code, not measured). A screen reader does not announce the new step.

The losses in the consent dialog, the remote telemetry switch and the Location card are criteria of TASK-3819, not of this task.

Evidence: OTGW-field-data/_comms/ux/review_3819_634dae971_2026-12-24.md (F3).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 At every new step (Begin, Continue, Finish, Back, the SAT answer, "Do not use a location" and "Later") the focus is on the heading of that step; the SAT step keeps its focus on No
- [ ] #2 Within a step the focus stays on the control that was pressed: the choice of the appliance, the MQTT switch and the connection test; an answer of the connection test that comes in later does not take the focus from a field in which the user types
- [ ] #3 The places that are right today stay right: keep or change the location, and the telemetry choice
- [ ] #4 A late language pack does not move the focus
- [ ] #5 A page test with real key presses is red on the code before the change and green after it
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24 19:35, otgw-webui, the places in v2.js on dev 4f4699563. The cause is the same everywhere: render() in startOnboarding() (10473) replaces the whole page. Measured: begin 10578, loc-next 10583. Read in the code only, to another step: to-mqtt 10582, back-welcome 10581, back-appliance 10586, back-mqtt 10600, back-sat 10602 (when it goes to another step than SAT), finish 10589 (when the next step is telemetry or the end), finish-tel 10601 (when the next step is the end), the SAT answer 10614 (when the next step is the end), "Do not use a location" and "Later" 10570 and 10571. Read in the code only, within a step: pick-gas and pick-hp 10579 and 10580, toggle-mqtt 10587, the connection test 10438 and 10447 to 10449. Already right: loc-keep 10584, loc-change 10585, the telemetry choice 10592 and 10597, the SAT step 10564. Not looked at: the separate SAT wizard, startSatOnboarding() (10647).
<!-- SECTION:NOTES:END -->
