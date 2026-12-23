---
id: TASK-3774
title: >-
  OTGW32 master mode: slower sending, about 1 message per second without a
  thermostat
status: To Do
assignee: []
created_date: '2026-12-23T17:49:15Z'
updated_date: '2026-12-23T18:02:13Z'
field_updated_at:
  content: '2026-12-23T18:02:13.362Z'
labels:
  - ot-direct
  - firmware
  - sat
milestone: 2.0.0
dependencies: []
priority: high
type: enhancement
ordinal: 3733000
workflow_history:
  - at: '2026-12-23T17:49:57Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, public message 1585345408840761396, 2026-12-23: "No it’s not needed. So let’s slow down the sending." and interactive 18:48: "ja, maak de twee taken voor het zendplan aan". Step 2 of OTGW-field-data/_comms/plan-slow-sending_2026-12-23.md; section 3 with its table is the version that counts. No milestone on purpose: Robert chooses the release after the bench measurement. Depends on the task for fair turns. Design: ADR-378 (Proposed, amends ADR-068). Today the gateway sends about 2 messages per second (calculated), up to 4.4.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Sergeant D has answered the question about a slower flame status (every 2 s), flow and return temperature, or the 24 hour rule has been applied
- [ ] #2 Host test on the real scheduler shows the intervals of section 3 and never more than 1150 ms between two frames; a change of the CH, DHW or cooling bit is sent at once
- [ ] #3 Robert has decided whether the update replaces a stored MI=100 on existing units, and the code follows that
- [ ] #4 Bench comparison before and after on an OTGW32: messages per second and age per MsgID
- [ ] #5 Settings help, manual and release notes describe the new pace
- [ ] #6 Robert has accepted ADR-378
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive, 2026-12-23 19:00: "taak 3774 gelijk in 2.0.0". 19:01: "We gaan niet meten, we gaan gelijk van 100ms, naar 1000ms." So AC1 (measure first, 900 ms as the other choice) is removed and the release is 2.0.0. The gap is 1000 ms. Risk that stays: a gap above 1150 ms between two frames is not ruled out beforehand; the normal bench comparison after the build reports the longest gap.
<!-- SECTION:NOTES:END -->
