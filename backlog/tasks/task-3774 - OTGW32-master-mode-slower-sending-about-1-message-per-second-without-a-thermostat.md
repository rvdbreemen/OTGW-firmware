---
id: TASK-3774
title: >-
  OTGW32 master mode: slower sending, about 1 message per second without a
  thermostat
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T17:49:15Z'
updated_date: '2026-12-24T01:33:25Z'
field_updated_at:
  status: '2026-12-24T01:28:44.803Z'
  assignee: '2026-12-24T01:28:44.803Z'
  content: '2026-12-24T01:33:25.205Z'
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
  - at: '2026-12-24T01:28:44Z'
    from: To Do
    status: In Progress
  - at: '2026-12-24T01:28:45Z'
    checked: {ac: [6]}
  - at: '2026-12-24T01:33:25Z'
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, public message 1585345408840761396, 2026-12-23: "No it’s not needed. So let’s slow down the sending." and interactive 18:48: "ja, maak de twee taken voor het zendplan aan". Step 2 of OTGW-field-data/_comms/plan-slow-sending_2026-12-23.md; section 3 with its table is the version that counts. No milestone on purpose: Robert chooses the release after the bench measurement. Depends on the task for fair turns. Design: ADR-378 (Accepted, amends ADR-068). Today the gateway sends about 2 messages per second (calculated), up to 4.4.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Sergeant D has been told about the slower flame status (every 2 s), flow and return temperature; the message id is in the notes. No answer is needed before it goes to dev.
- [ ] #2 Host test on the real scheduler shows the intervals of section 3 and never more than 1150 ms between two frames; a change of the CH, DHW or cooling bit is sent at once
- [ ] #3 Robert has decided whether the update replaces a stored MI=100 on existing units, and the code follows that
- [ ] #4 Bench comparison before and after on an OTGW32: messages per second and age per MsgID
- [ ] #5 Settings help, manual and release notes describe the new pace
- [x] #6 Robert has accepted ADR-378
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive, 2026-12-23 19:00: "taak 3774 gelijk in 2.0.0". 19:01: "We gaan niet meten, we gaan gelijk van 100ms, naar 1000ms." So AC1 (measure first, 900 ms as the other choice) is removed and the release is 2.0.0. The gap is 1000 ms. Risk that stays: a gap above 1150 ms between two frames is not ruled out beforehand; the normal bench comparison after the build reports the longest gap.

Robert, interactive in the session of otgw-dev-2, 02:20 on 2026-12-24: 'Ik heb dat rustiger zenden goedgekeurd, Sergeant D gaat niet over de techniek, maar over SAT. Dus hoezo vraag je dat uberhaubt aan hem?' and 'Dus ik kies ervoor om Sergeant D niet te vragen, implementeer het. En meld het bij hem, en als hij dan nog opmerkingen heeft, dan kunnen we dat alsnog verwerken.' So this task no longer waits for an answer from Sergeant D or for 24 hours. Option A of the posted question is built: the calm speed at every start, 500 ms only during SAT's CS / PM=25 flood. BlueFlame posts a notice. Remarks are worked in later. It still lands in one build with TASK-3773, after green tests and the bench. AC1 changed for that reason; ADR-378 has the same change.

Old text of AC1: Sergeant D has answered the question about a slower flame status (every 2 s), flow and return temperature, or the 24 hour rule has been applied

AC6: Robert, interactive 19:10 on 2026-12-23: "Ja, accepteren (Recommended)"; the ADR is Accepted on dev.

AC1: the notice to Sergeant D is message 1585467636454785136 (2026-12-24, 02:22), read back by the coordinator.
<!-- SECTION:NOTES:END -->
