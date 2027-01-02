---
id: TASK-4081
title: >-
  Registration record takes the boiler and thermostat that the user filled in:
  collection point and dashboard
status: To Do
assignee:
  - '@claude-dashboard-builder'
created_date: '2027-01-02T19:21:15Z'
updated_date: '2027-01-02T19:21:45Z'
field_updated_at:
  content: '2027-01-02T19:21:45.937Z'
labels: []
milestone: 2.2.0
dependencies: []
ordinal: 3926000
workflow_history:
  - at: '2027-01-02T19:21:17Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The user can fill in the boiler and the thermostat on a Settings card of the gateway. This task is the side that receives it: new fields in the registration record at the collection point (PocketBase), and the dashboard that shows them. It goes live before the firmware part.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The collection point accepts maker and name for boiler and thermostat in the registration record, and an older firmware without these fields still registers
- [ ] #2 A name is at most 40 characters and matches a safe pattern that allows accented letters; anything else is refused, and the dashboard escapes every value (tests with script text in the name)
- [ ] #3 A later report replaces the older rows of the same gateway, and an emptied field is really gone from the server, also from derived rows
- [ ] #4 The values fall under the 24 months of ADR-437 and under removal on request
- [ ] #5 The dashboard shows "filled in by the user" and "measured through OpenTherm" apart and never merges them
- [ ] #6 Robert said yes to the change of the live database before it ran, and it is live before the firmware that sends the fields
- [ ] #7 Tests are red on the old code and green on the change
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, Discord DM 1588999759085965457, 2027-01-02 20:17: "Aanvullend, maak op de settings een kaart waar de gebruiker zelf het type ketel cq. fabrikant, en een vrije tekstveld met ketel naam. Doe het zelfde voor de thermostaat. Die gegevens als de gebruiker ze zelf invult, worden dan doorgegeven via een registratie record naar de backend. Dit alles kan dus alleen als de gebruiker ook meedoet met het leveren van gegevens." The other half is TASK-4082.

Open, asked to Robert by OMP-Coordinator: does "meedoet" mean that the registration is on, or only that remote telemetry is on? Also open: without taking part, is the card hidden, or can the user still fill it in for the gateway alone? Do not build this part before his answer.

Design points from Claude-dashboard-builder, passed on by OMP-Coordinator on 2027-01-02 at 20:19, not decided by Robert one by one. (1) New fields need a database migration, with a yes from Robert, and the collection point goes first. (2) The gateway reports only after the first setup and after a change of firmware, so a change needs an extra report; the limit is 10 registrations per hour per sender. (3) A report replaces the older rows of the gateway, so it always holds the complete record. (4) Anyone can write to the free text without a login: at most 40 characters, a safe pattern, always escaped. (5) Maker is a list from the maker table plus "other". (6) The dashboard keeps filled in and measured apart. (7) Kept 24 months (ADR-437); emptying really removes the text.
<!-- SECTION:NOTES:END -->
